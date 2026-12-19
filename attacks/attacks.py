"""独立攻击工具。输入输出为一维 float64；不自动归一化或削波。"""
import numpy as np


def apply_attack(audio, name, **kw):
    x = np.asarray(audio, dtype=np.float64)
    if x.ndim != 1 or x.size == 0 or not np.all(np.isfinite(x)):
        raise ValueError("audio must be a nonempty finite 1D array")
    name = name.upper()
    if name == "AM":
        gain = float(kw.pop("gain", 0.8))
        if not np.isfinite(gain) or gain <= 0:
            raise ValueError("gain must be positive and finite")
        result = x * gain
    elif name == "AWGN":
        snr_db = float(kw.pop("snr_db", 20))
        seed = kw.pop("seed", None)
        if not np.isfinite(snr_db):
            raise ValueError("snr_db must be finite")
        sigma = np.sqrt(np.mean(x*x) * 10**(-snr_db/10))
        result = x + np.random.default_rng(seed).normal(0, sigma, x.size)
    elif name == "LPF":
        from scipy.signal import butter, sosfiltfilt
        fs = float(kw.pop("fs", 44100))
        cutoff = float(kw.pop("cutoff", 8000))
        order = kw.pop("order", 6)
        if not np.isfinite(fs) or not np.isfinite(cutoff) or not 0 < cutoff < fs/2:
            raise ValueError("cutoff must lie between 0 and Nyquist")
        result = sosfiltfilt(butter(order, cutoff, fs=fs, output="sos"), x)
    elif name in ("PSM", "TSM"):
        import librosa
        factor = float(kw.pop("factor", 1.0))
        if not np.isfinite(factor) or not 0.5 <= factor <= 2:
            raise ValueError("factor must lie in [0.5, 2]")
        # Explicit STFT conditions for reproducibility. With no overrides,
        # preserve librosa's original defaults and the existing baseline.
        options = {}
        if any(key in kw for key in ('n_fft','hop_length','window')):
            n_fft = kw.pop('n_fft',2048)
            hop = kw.pop('hop_length',None)
            window = kw.pop('window','hann')
            if type(n_fft) is not int or n_fft<32:
                raise ValueError('n_fft must be an integer at least 32')
            if hop is None:hop=n_fft//4
            if type(hop) is not int or not 0<hop<=n_fft:
                raise ValueError('hop_length must lie in [1, n_fft]')
            if window not in ('hann','sqrt_hann'):
                raise ValueError('window must be hann or sqrt_hann')
            if window=='sqrt_hann':
                from scipy.signal.windows import hann
                window=np.sqrt(hann(n_fft,sym=False))
            options=dict(n_fft=n_fft,hop_length=hop,window=window)
        if name == "PSM":
            fs = kw.pop("fs", 44100)
            if not isinstance(fs, int) or fs <= 0:
                raise ValueError("fs must be a positive integer")
            result = librosa.effects.pitch_shift(x, sr=fs, n_steps=12*np.log2(factor),**options)
        else:
            # factor is playback speed: >1 means shorter duration, unchanged pitch.
            result = librosa.effects.time_stretch(x, rate=factor,**options)
    elif name == "SCALE_RESAMPLE":
        from scipy.signal import resample
        factor = float(kw.pop("factor", 1.0))
        if not np.isfinite(factor) or factor <= 0:
            raise ValueError("factor must be positive and finite")
        length = round(len(x)/factor)
        if length < 1:
            raise ValueError("factor leaves no output samples")
        # Changes duration and pitch together. This is not duration-preserving PSM.
        result = resample(x, length)
    elif name == "MF":
        from scipy.signal import medfilt
        window = kw.pop("window", 3)
        if not isinstance(window, int) or window < 1 or window % 2 == 0 or window > len(x):
            raise ValueError("window must be a positive odd integer no longer than audio")
        result = medfilt(x, kernel_size=window)
    elif name == "RS":
        from scipy.signal import resample_poly
        from math import gcd
        fs = kw.pop("fs", 44100)
        target_fs = kw.pop("target_fs", 22050)
        if any(not isinstance(v, int) or v <= 0 for v in (fs, target_fs)) or target_fs >= fs:
            raise ValueError("sample rates must be positive integers; target_fs must be below fs")
        divisor = gcd(fs, target_fs)
        down = resample_poly(x, target_fs//divisor, fs//divisor)
        result = resample_poly(down, fs//divisor, target_fs//divisor)[:len(x)]
    elif name == "RQ":
        bits = kw.pop("bits", 8)
        if not isinstance(bits, int) or not 2 <= bits <= 16:
            raise ValueError("bits must be an integer between 2 and 16")
        # Signed PCM quantization, including saturation at the representable limits.
        scale = 2**(bits-1)
        result = np.clip(np.rint(x*scale), -scale, scale-1)/scale
    elif name == "JIT":
        interval = kw.pop("interval", 100)
        seed = kw.pop("seed", None)
        if type(interval) is not int or interval < 2:
            raise ValueError("interval must be an integer >=2")
        count = len(x)//interval
        rng = np.random.default_rng(seed)
        indices = np.arange(count)*interval + rng.integers(0, interval, count)
        keep = np.ones(len(x), dtype=bool)
        keep[indices] = False
        result = x[keep]
    elif name == "CRP":
        fraction = float(kw.pop("fraction", 0.01))
        random_position = kw.pop("random_position", False)
        seed = kw.pop("seed", None)
        position = float(kw.pop("position", 0.5))
        if not 0 < fraction < 1 or not 0 <= position <= 1:
            raise ValueError("fraction must be in (0,1), position in [0,1]")
        count = max(1, round(len(x)*fraction))
        if count >= len(x):
            raise ValueError("cropping must leave at least one sample")
        start = (int(np.random.default_rng(seed).integers(0, len(x)-count+1))
                 if random_position else round((len(x)-count)*position))
        result = np.concatenate((x[:start], x[start+count:]))
    elif name == "MP3":
        import shutil
        import subprocess
        import tempfile
        from pathlib import Path
        fs = kw.pop("fs", 44100)
        bitrate = kw.pop("bitrate", 128)
        executable = kw.pop("ffmpeg", "ffmpeg")
        if not isinstance(fs, int) or fs <= 0:
            raise ValueError("fs must be a positive integer")
        if bitrate not in (64, 128):
            raise ValueError("bitrate must be 64 or 128 kbps")
        if kw:
            raise TypeError(f"unknown parameters: {sorted(kw)}")
        if shutil.which(executable) is None:
            if executable == "ffmpeg":
                try:
                    import imageio_ffmpeg
                    executable = imageio_ffmpeg.get_ffmpeg_exe()
                except ImportError as exc:
                    raise RuntimeError("MP3 requires ffmpeg or imageio-ffmpeg") from exc
            else:
                raise RuntimeError("MP3 requires ffmpeg on PATH or an explicit ffmpeg path")
        with tempfile.TemporaryDirectory(prefix="watermark-mp3-") as folder:
            encoded = str(Path(folder) / "attack.mp3")
            raw = x.astype("<f8").tobytes()
            subprocess.run([executable, "-v", "error", "-y", "-f", "f64le",
                            "-ar", str(fs), "-ac", "1", "-i", "pipe:0",
                            "-c:a", "libmp3lame", "-b:a", f"{bitrate}k", encoded],
                           input=raw, capture_output=True, check=True)
            decoded = subprocess.run([executable, "-v", "error", "-i", encoded,
                                      "-f", "f64le", "-ar", str(fs), "-ac", "1", "pipe:1"],
                                     capture_output=True, check=True)
            result = np.frombuffer(decoded.stdout, dtype="<f8").copy()
    else:
        raise ValueError(f"unsupported attack: {name}")
    if kw:
        raise TypeError(f"unknown parameters: {sorted(kw)}")
    return np.asarray(result, dtype=np.float64)
