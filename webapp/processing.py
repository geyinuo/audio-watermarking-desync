"""One request in memory. Extraction never receives the reference bits."""
import io
import json
import math
import subprocess

import imageio_ffmpeg

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

from attacks import apply_attack
from config import PARAMS
from core.crypto import encrypt, decrypt
from core.embed import embed
from core.crop_recovery import recover_crop
from experiments.extract_crop import format_payload
from experiments.transcode import aac_roundtrip
from core.extract import extract_diagnostics
from experiments.temporal_decoder import temporal_variants
from metrics import snr
from .plot import bit_chart

FS = PARAMS["fs"]
METHOD = "qim_desync"
DEFAULTS = dict(mode="embed", watermark="", bps="30", bit_count=0, strength=0.23,
                scramble=True, attack="none")
ATTACKS = {
    "none": ("NONE", {}),
    "noise": ("AWGN", dict(snr_db=15, seed=42)),
    "pitch": ("PSM", dict(factor=1.1, fs=FS)),
    "tempo": ("TSM", dict(factor=1.1)),
    "cascade": ("CASCADE", dict(bitrate=64, factor=1.1, snr_db=20, seed=42)),
    "crop": ("CRP", dict(fraction=0.1, random_position=True, seed=42)),
}


def settings(raw):
    if not isinstance(raw, dict) or raw.keys() - DEFAULTS.keys():
        raise ValueError("参数应为 JSON 对象，且只能包含本方法的字段。")
    p = DEFAULTS | raw
    if p["mode"] not in ("embed", "extract") or p["bps"] not in ("30", "40"):
        raise ValueError("请选择有效的操作和水印速率。")
    if type(p["strength"]) not in (float, int) or not 0.1 <= p["strength"] <= 0.6:
        raise ValueError("嵌入强度须在 0.10 至 0.60 之间。")
    if type(p["scramble"]) is not bool or not isinstance(p["attack"], str) or p["attack"] not in ATTACKS:
        raise ValueError("请检查置乱开关和测试类型。")
    if type(p["bit_count"]) is not int or not 0 <= p["bit_count"] <= 8000:
        raise ValueError("水印位数须为 0 至 8000 的整数。")
    text = p["watermark"]
    if not isinstance(text, str) or len(text) > 8000 or set(text) - set("01"):
        raise ValueError("水印只能由 0 和 1 组成，最多 8000 位。")
    if text and p["bit_count"] not in (0, len(text)):
        raise ValueError("水印长度与指定位数不一致，请把位数设为 0 或填写实际长度。")
    if p["mode"] == "extract" and p["attack"] != "none":
        raise ValueError("单独提取时请选择“不做处理”。")
    return p


def decode(stream):
    try:
        with sf.SoundFile(stream) as src:
            if src.format not in ("WAV", "WAVEX", "MP3", "FLAC"):
                raise ValueError("只支持 WAV、MP3 或 FLAC 音频。")
            rate = src.samplerate
            if src.channels not in (1, 2) or not 8000 <= rate <= 96000:
                raise ValueError("请使用 8–96 kHz 的单声道或双声道音频。")
            if not rate // 2 <= len(src) <= rate * 200:
                raise ValueError("音频时长需在 0.5 到 200 秒之间。")
            x = src.read(dtype="float64", always_2d=True).mean(axis=1)
    except (sf.LibsndfileError, RuntimeError) as exc:
        raise ValueError("无法解码文件，请上传有效的 WAV、MP3 或 FLAC。") from exc
    if rate != FS:
        divisor = math.gcd(rate, FS)
        x = resample_poly(x, FS // divisor, rate // divisor)
    if x.size < FS // 2 or not np.isfinite(x).all() or np.max(np.abs(x)) < 1e-8:
        raise ValueError("音频太短、含异常值或为静音，请更换文件。")
    return x


def export_pcm(audio):
    # Decode the exact bytes handed to the user, including PCM rounding.
    if not np.isfinite(audio).all():
        raise ValueError("音频处理出现非有限值。")
    gain = min(1., 0.999 / max(1e-12, float(np.max(np.abs(audio)))))
    stream = io.BytesIO()
    sf.write(stream, audio * gain, FS, format="WAV", subtype="PCM_16")
    stream.seek(0)
    decoded, _ = sf.read(stream, dtype="float64")
    return stream.getvalue(), decoded, gain


def bit_string(bits):
    return "".join(map(str, bits.tolist()))


def process(stream, raw):
    options = settings(raw)
    host = decode(stream)
    text = options["watermark"]
    n = len(text) or options["bit_count"] or round(len(host) * int(options["bps"]) / FS)
    if not 1 <= n <= min(8000, len(host) // 128):
        raise ValueError("音频太短，无法容纳这些比特。请缩短水印或使用更长的音频。")
    params = dict(PARAMS, n_bits=n, k=options["strength"])
    reference = np.array(list(text), dtype=np.uint8) if text else None
    name, attack_settings = ATTACKS[options["attack"]]
    report = dict(method=METHOD, mode=options["mode"], n_bits=n, fs=FS,
                  duration_s=len(host)/FS, k=params["k"], scramble=options["scramble"],
                  attack=name, attack_settings=attack_settings, search=True)
    files = {}
    received = host
    if options["mode"] == "embed":
        if reference is None:
            reference = np.random.default_rng(42).integers(0, 2, n)
            report["seed"] = 42
        bits = encrypt(reference) if options["scramble"] else reference
        marked = embed(host, bits, params)
        wav, received, gain = export_pcm(marked)
        files["watermarked.wav"] = ("audio", "含水印音频", wav)
        quality = snr(host, received)
        report.update(output_gain=gain, snr_db=quality if np.isfinite(quality) else None)
        if name != "NONE":
            clean = extract_diagnostics(received, params)["bits"]
            report["clean_ber"] = float(np.mean(bits != clean))
            if name == "CASCADE":
                try:
                    mp3 = apply_attack(received, "MP3", fs=FS, bitrate=attack_settings["bitrate"],
                                       ffmpeg=imageio_ffmpeg.get_ffmpeg_exe())
                    faster = apply_attack(aac_roundtrip(mp3), "TSM", factor=attack_settings["factor"])
                    attacked = apply_attack(faster, "AWGN", snr_db=attack_settings["snr_db"],
                                            seed=attack_settings["seed"])
                except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
                    raise ValueError("组合转码失败，请检查 FFmpeg 的 MP3 和 AAC 支持。") from exc
            else:
                attacked = apply_attack(received, name, **attack_settings)
            wav, received, report["attack_gain"] = export_pcm(attacked)
            files["processed.wav"] = ("audio", "测试处理后的音频", wav)
    result = extract_diagnostics(received, params)
    recovered = decrypt(result["bits"]) if options["scramble"] else result["bits"]
    report.update(estimated_factor=result["estimated_factor"], extracted=bit_string(recovered),
                  reference=None, ber=None, errors=None)
    if reference is None:
        message = f"提取 {n} 位，未提供参考水印，无法判定是否匹配。"
    else:
        errors = int(np.count_nonzero(reference != recovered))
        report.update(reference=bit_string(reference), errors=errors, ber=errors/n)
        message = f"共 {n} 位，读错 {errors} 位，误码率 {errors/n:.2%}。"
    if name != "NONE":
        message = f"处理前误码率 {report['clean_ber']:.2%}。测试后默认方案" + message
    if options["mode"] == "extract":
        preview = " ".join(report["extracted"][i:i+8] for i in range(0, min(n, 32), 8))
        message += f" 读出{'前 32 位' if n > 32 else '水印'}为 {preview}。"
    elif report["snr_db"] is not None:
        message += f" 嵌入信噪比 {report['snr_db']:.2f} dB，估计频率缩放因子 {result['estimated_factor']:.2f}。"
    if name == "CRP":
        try:
            variant = recover_crop(received, params, len(host))
        except ValueError:
            message += " 裁剪后有效帧不足或缺口位置不明确，仅显示默认结果。"
            report["crop_status"] = "unavailable"
        else:
            payload = format_payload(variant, options["scramble"])
            erased = payload.count("?")
            kept_errors = sum(a != b and b != "?" for a, b in zip(report["reference"], payload))
            # Fill the encrypted gap with zero only for full-length scoring.
            filled = np.where(variant["valid"], variant["bits"], 0)
            count = int(np.count_nonzero(bits != filled))
            report["comparison"] = dict(method="裁剪对齐（补零）", errors=count, ber=count/n,
                                        extracted=payload, errors_saved=errors-count,
                                        original_samples=len(host), erased=erased,
                                        retained_errors=kept_errors, retained_ber=kept_errors/(n-erased))
            message += (f" 按原长度对齐后，估计缺失 {erased} 位，保留部分读错 {kept_errors} 位。"
                        f"缺口在解码前补零计分，全长误码率 {count/n:.2%}。")
    if name in ("AWGN", "PSM", "TSM", "CASCADE"):
        # Select by user-requested scenario, never by comparing against reference.
        if name == "AWGN":
            label = "噪声补偿"
            variant = extract_diagnostics(received, dict(params, noise_compensation=True))
        else:
            label = "相邻帧与定位校正"
            key = "localized"
            if not text:
                key = "balanced"
                label = "定位与比特平衡"
            corrected = params
            if name == "CASCADE":
                label = "噪声与定位校正"
                corrected = dict(params, noise_compensation=True)
            variant = temporal_variants(received, corrected)[key]
        alt = decrypt(variant["bits"]) if options["scramble"] else variant["bits"]
        count = int(np.count_nonzero(reference != alt))
        delta = errors - count
        report["comparison"] = dict(method=label, errors=count, ber=count/n,
                                    extracted=bit_string(alt), errors_saved=delta,
                                    estimated_factor=variant["estimated_factor"])
        effect = "两者持平" if not delta else f"{'少' if delta > 0 else '多'}读错 {abs(delta)} 位"
        message += f" 同一音频用{label}读错 {count} 位（{count/n:.2%}），{effect}。"
    files["bits.png"] = ("image", "水印读取结果", bit_chart(recovered, reference, report))
    files["report.json"] = ("json", "完整水印与实验指标",
                            json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False).encode())
    return message, files
