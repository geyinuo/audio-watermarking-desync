"""残差引导缩放因子估计（论文 §II-D，Algorithm 2 与 Eq.(28)）。

这是本文的核心创新：去同步攻击（TSM/PSM/重采样）会把水印频段从 [f1,f2]、
[f3,f4] 错位到 [L·f1,L·f2]、[L·f3,L·f4]，固定频段提取就会读错位置、BER 崩。
解法是遍历候选缩放因子 L，找到让"QIM 指纹残差"最小的那个 L。
"""
from decimal import Decimal

import numpy as np

from .common import band_indices, validate_parameters


def estimate_noise_power(spectrum):
    """Experimental white-noise variance from the top 10% of DCT bins.

    For N(0,sigma²), median(abs(X)) = 0.67449 sigma. Assumes little music
    energy near Nyquist. No access to the original, watermark or attack level.
    """
    high = spectrum[:, 9 * spectrum.shape[1] // 10:]
    return float((np.median(np.abs(high)) / 0.6744897501960817) ** 2)


def band_norms(band, noise_power):
    norms = np.linalg.norm(band, axis=1)
    if noise_power == 0:
        return norms
    return np.sqrt(np.maximum(norms**2 - band.shape[1] * noise_power, 0.0))


def scaling_residuals(frames_dct, frame_len, params):
    """返回搜索区间内每个有效候选的缩放因子、步长和残差。

    调用方负责先 frame_audio + dct（否则每个候选都重做一次 DCT，慢 51 倍）。

    依据论文 Eq.(28)：
        L = argmin_{L∈[L1,L2]} (1/Γ_L) · Σ_i | mod(Υ̂_Lᵢ, Γ_L/2) − Γ_L/4 |
    其中 Υ̂_Lᵢ 从 [L·f3, L·f4] 取，Γ_L = k·mean(Υα)，Υα 从 [L·f1, L·f2] 取。

    两个需要明确的实现选择：
    1. Algorithm 2 第 8 步未写 1/Γ_L，正文 Eq.(21)/(28) 则包含它。
       本实现遵循正文。省略归一化会改变不同候选频带的相对权重；
       但共同的正幅度缩放只会将未归一化残差同时乘以同一常数，
       不会因此改变其 argmin，不能据此声称未归一化版本不抗幅度缩放。
    2. 指纹 mod(Υ̂, Γ/2) = Γ/4 是"不依赖已知比特就能搜"的根本原因：
       比特 0/1 的标记在 mod Γ/2 下都塌缩到同一个值 Γ/4。
    """
    validate_parameters(params, frame_len, use_search=True)
    if frames_dct.ndim != 2 or frames_dct.shape[1] != frame_len or not len(frames_dct) or not np.all(np.isfinite(frames_dct)):
        raise ValueError("invalid DCT frames")
    fs = params["fs"]
    k = params["k"]
    f1, f2 = params["f1"], params["f2"]
    f3, f4 = params["f3"], params["f4"]

    # 使用十进制配置生成网格，避免浮点累加漂移或最后一步越过上限。
    lo, hi, step = (Decimal(str(params[key])) for key in ("L1", "L2", "search_step"))
    candidates = (float(lo + i * step) for i in range(int((hi - lo) // step) + 1))

    power = estimate_noise_power(frames_dct) if params.get("noise_compensation") else 0.0
    profile = []
    for Lt in candidates:
        s_a, e_a = band_indices(frame_len, Lt * f1, Lt * f2, fs)
        s_b, e_b = band_indices(frame_len, Lt * f3, Lt * f4, fs)
        if e_a - s_a < 1 or e_b - s_b < 1:
            continue  # 频段为空（极端 L 下可能发生），跳过该候选

        # 所有帧一起向量化算范数，避免逐帧循环
        u_alpha = band_norms(frames_dct[:, s_a:e_a], power)
        u_beta = band_norms(frames_dct[:, s_b:e_b], power)

        gamma = k * u_alpha.mean()
        if gamma < 1e-12:
            continue  # 低频段能量为 0，量化步长无意义

        # Eq.(28)：np.mod（非负模）而非 np.fmod；1/gamma 归一化不能省。
        residual = np.abs(np.mod(u_beta, gamma / 2.0) - gamma / 4.0).sum() / gamma

        profile.append(dict(factor=float(Lt), gamma=float(gamma), residual=float(residual)))
    if not profile:
        raise ValueError("no valid scaling candidate with sufficient energy")
    return profile


def estimate_scaling_factor(frames_dct, frame_len, params):
    """Use exactly the Eq.28 profile; earliest minimum wins as before."""
    return min(scaling_residuals(frames_dct, frame_len, params), key=lambda row: row["residual"])["factor"]
