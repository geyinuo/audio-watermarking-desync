"""残差引导搜索的合成验证：已知缩放因子 L 的去同步攻击下，应找回 L 且 BER 达标。

攻击模型（论文 Eq.(24)）：去同步攻击把频率轴缩放 L 倍。这里用 scipy 的
resample 把信号长度变为原来的 1/L 来合成——长度 ×(1/L) ⇒ 频率 ×L，
正好把水印频段从 [f3,f4] 推到 [L·f3, L·f4]。

运行（项目根目录）：python -m tests.test_search
"""
import numpy as np
from scipy.fft import dct
from scipy.signal import resample

from config import PARAMS
from core.common import frame_audio
from core.embed import embed
from core.extract import extract
from core.search import estimate_scaling_factor


def ber(a, b):
    return float(np.mean(np.asarray(a) != np.asarray(b)))


def desync_attack(wm, L):
    """TSM/PSM 的理想模型：resample 到 len/L，频率轴缩放 L 倍。"""
    return resample(wm, int(round(len(wm) / L)))


def main():
    rng = np.random.default_rng(7)
    fs = PARAMS["fs"]
    host = rng.standard_normal(fs * 2)
    host = host / np.max(np.abs(host))
    bits = rng.integers(0, 2, PARAMS["n_bits"])
    wm = embed(host, bits, PARAMS)

    print("=" * 60)
    print("残差引导搜索测试（已知缩放因子的合成去同步攻击）")
    print("=" * 60)
    for L_true in [0.8, 1.0, 1.2]:
        attacked = wm if L_true == 1.0 else desync_attack(wm, L_true)

        # 端到端：extract 内部 use_search=True 会先搜 L 再解码
        recovered = extract(attacked, PARAMS, use_search=True)

        # 单独显示搜索找到的 L，便于核对
        frames, frame_len = frame_audio(attacked, PARAMS["n_bits"])
        frames_dct = dct(frames, type=2, norm="ortho", axis=1)
        L_est = estimate_scaling_factor(frames_dct, frame_len, PARAMS)

        err = ber(bits, recovered)
        print(f"L_true = {L_true}   L_est = {L_est:.3f}   BER = {err:.4f}")
        assert abs(L_est - L_true) < PARAMS["search_step"] + 1e-6, \
            f"搜索偏差过大：L_true={L_true}, L_est={L_est}"
        assert err <= 0.2, f"BER 不达标：{err}"

    print("=" * 60)
    print("PASS：三个缩放因子都能找回，且解码 BER 达标")


if __name__ == "__main__":
    main()
