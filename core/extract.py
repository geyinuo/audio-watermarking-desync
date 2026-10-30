"""解码端：从（可能被攻击过的）音频里提取水印比特。

对应论文 §II-D。Phase 1 只做固定频段提取（use_search=False）；
残差引导频段搜索（use_search=True，本文创新点）是 Phase 2，先留接口。
"""
import numpy as np
from scipy.fft import dct

from .common import frame_audio, band_singular_value, compute_gamma, nearest_mark
from .search import estimate_scaling_factor


def decode_qim(u_hat, gamma):
    """最小距离解码：判断 u_hat 更接近比特0（4k+3）还是比特1（4k+1）的标记。"""
    q0 = nearest_mark(u_hat, gamma, 0)
    q1 = nearest_mark(u_hat, gamma, 1)
    return 0 if abs(u_hat - q0) < abs(u_hat - q1) else 1


def extract(audio, params, use_search=True):
    """从收到的音频提取比特。

    n_bits 从 params["n_bits"] 读，必须和嵌入时一致。
    按帧数重新分帧（不是固定帧长），以应对时间缩放类攻击。
    """
    fs = params["fs"]
    n_bits = params["n_bits"]
    frames, frame_len = frame_audio(audio, n_bits)
    frames_dct = dct(frames, type=2, norm="ortho", axis=1)

    # ① 去同步攻击会把频段错位到 [L·f1,L·f2]/[L·f3,L·f4]，先估计 L。
    #    use_search=False 则固定 L=1，等价于 Phase 1 的固定频段提取。
    L = estimate_scaling_factor(frames_dct, frame_len, params) if use_search else 1.0

    # ② Γ 用缩放后的低频段 [L·f1, L·f2] 重算。
    #    必须从收到的信号算，绝不复用嵌入端存的值（攻击会改变它）。
    gamma = compute_gamma(frames_dct, params,
                          f_lo=L * params["f1"], f_hi=L * params["f2"])

    # ③ 用缩放后的中频段 [L·f3, L·f4] 做最小距离解码。
    bits = np.zeros(n_bits, dtype=np.int64)
    for i in range(n_bits):
        u_hat = band_singular_value(frames_dct[i], L * params["f3"], L * params["f4"], fs)
        bits[i] = decode_qim(u_hat, gamma)
    return bits
