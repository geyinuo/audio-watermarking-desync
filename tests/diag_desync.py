"""去同步攻击诊断：分别看"估计的 L 对不对"和"解码 BER"，定位问题出在哪一环。

用法（在项目根目录）：
    ./.venv/Scripts/python.exe -m tests.diag_desync
"""
import numpy as np
from scipy.fft import dct

from attacks import apply_attack
from config import PARAMS
from core.common import band_indices, frame_audio
from core.embed import embed
from core.extract import extract
from core.search import estimate_scaling_factor
from metrics import ber


def main():
    rng = np.random.default_rng(42)
    fs = PARAMS["fs"]
    host = 0.8 * rng.standard_normal(2 * fs)
    host /= np.max(np.abs(host))
    bits = rng.integers(0, 2, PARAMS["n_bits"])
    marked = embed(host, bits, PARAMS)

    cases = [("NONE", {})]
    for name in ("SCALE_RESAMPLE", "PSM", "TSM"):
        for f in (0.8, 0.9, 1.1, 1.2):
            cases.append((name, {"factor": f, **({"fs": fs} if name == "PSM" else {})}))

    print(f"{'attack':15}{'factor':>7}{'len':>9}{'L_est':>7}{'BER(fix)':>10}{'BER(search)':>13}")
    print("-" * 64)
    for name, kw in cases:
        attacked = marked if name == "NONE" else apply_attack(marked, name, **kw)

        frames, frame_len = frame_audio(attacked, PARAMS["n_bits"])
        frames_dct = dct(frames, type=2, norm="ortho", axis=1)
        L_est = estimate_scaling_factor(frames_dct, frame_len, PARAMS)

        b_fix = ber(bits, extract(attacked, PARAMS, use_search=False))
        b_srch = ber(bits, extract(attacked, PARAMS, use_search=True))
        factor = kw.get("factor", 1.0)
        print(f"{name:15}{factor:>7.1f}{len(attacked):>9}{L_est:>7.2f}"
              f"{b_fix:>10.4f}{b_srch:>13.4f}")

    # 参考：攻击后低频段/中频段能量相对原始的变化
    print("\n注：SCALE_RESAMPLE 是论文 Eq.(24) 的理想频率缩放模型；")
    print("    PSM=librosa 保时长变调，TSM=librosa 保音高变速。")


if __name__ == "__main__":
    main()
