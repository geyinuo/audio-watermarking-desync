"""残差引导缩放因子估计（论文 §II-D，Algorithm 2 与 Eq.(28)）。

这是本文的核心创新：去同步攻击（TSM/PSM/重采样）会把水印频段从 [f1,f2]、
[f3,f4] 错位到 [L·f1,L·f2]、[L·f3,L·f4]，固定频段提取就会读错位置、BER 崩。
解法是遍历候选缩放因子 L，找到让"QIM 指纹残差"最小的那个 L。
"""
import numpy as np

from .common import band_indices


def estimate_scaling_factor(frames_dct, frame_len, params):
    """在已 DCT 的帧上估计缩放因子 L，返回 argmin 的 L（float）。

    调用方负责先 frame_audio + dct（否则每个候选都重做一次 DCT，慢 51 倍）。

    依据论文 Eq.(28)：
        L = argmin_{L∈[L1,L2]} (1/Γ_L) · Σ_i | mod(Υ̂_Lᵢ, Γ_L/2) − Γ_L/4 |
    其中 Υ̂_Lᵢ 从 [L·f3, L·f4] 取，Γ_L = k·mean(Υα)，Υα 从 [L·f1, L·f2] 取。

    ⚠️ 两个论文坑（写代码前先说清楚）：
    1. Algorithm 2 第 8 步漏了 1/Γ_L，但正文 Eq.(28) 与分析节 Eq.(25)-(34)
       都带它。归一化必须保留，否则 argmin 被 Γ_L 随 L 的变化带偏，
       且不抗幅度缩放（Eq.(34) 专门证明归一化后残差对幅度缩放不变）。
    2. 指纹 mod(Υ̂, Γ/2) = Γ/4 是"不依赖已知比特就能搜"的根本原因：
       比特 0/1 的标记在 mod Γ/2 下都塌缩到同一个值 Γ/4。
    """
    fs = params["fs"]
    k = params["k"]
    f1, f2 = params["f1"], params["f2"]
    f3, f4 = params["f3"], params["f4"]

    candidates = np.arange(params["L1"], params["L2"] + params["search_step"] / 2,
                           params["search_step"])

    best_residual = np.inf
    best_L = 1.0
    for Lt in candidates:
        s_a, e_a = band_indices(frame_len, Lt * f1, Lt * f2, fs)
        s_b, e_b = band_indices(frame_len, Lt * f3, Lt * f4, fs)
        if e_a - s_a < 1 or e_b - s_b < 1:
            continue  # 频段为空（极端 L 下可能发生），跳过该候选

        # 所有帧一起向量化算范数，避免逐帧循环
        u_alpha = np.linalg.norm(frames_dct[:, s_a:e_a], axis=1)
        u_beta = np.linalg.norm(frames_dct[:, s_b:e_b], axis=1)

        gamma = k * u_alpha.mean()
        if gamma < 1e-12:
            continue  # 低频段能量为 0，量化步长无意义

        # Eq.(28)：np.mod（非负模）而非 np.fmod；1/gamma 归一化不能省。
        residual = np.abs(np.mod(u_beta, gamma / 2.0) - gamma / 4.0).sum() / gamma

        if residual < best_residual:
            best_residual = residual
            best_L = float(Lt)

    return best_L
