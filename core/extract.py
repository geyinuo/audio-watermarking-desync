"""解码端：从（可能被攻击过的）音频里提取水印比特。

默认按论文 §II-D 做残差搜索，use_search=False 用于固定频段对照。
noise_compensation 为可选的白噪声补偿实验，默认关闭。
"""
import numpy as np
from scipy.fft import dct

from .common import frame_audio, band_singular_value, compute_gamma, nearest_mark, validate_parameters, require_gamma
from .common import band_indices
from .search import estimate_scaling_factor, estimate_noise_power, band_norms


def decode_qim(u_hat, gamma):
    """最小距离解码：判断 u_hat 更接近比特0（4k+3）还是比特1（4k+1）的标记。"""
    q0 = nearest_mark(u_hat, gamma, 0)
    q1 = nearest_mark(u_hat, gamma, 1)
    return 0 if abs(u_hat - q0) < abs(u_hat - q1) else 1


def extract_diagnostics(audio, params, use_search=True, *, diagnostic_factor=None):
    """从收到的音频提取比特。

    n_bits 从 params["n_bits"] 读，必须和嵌入时一致。
    按帧数重新分帧（不是固定帧长），以应对时间缩放类攻击。
    """
    if diagnostic_factor is not None and (not np.isfinite(diagnostic_factor) or diagnostic_factor <= 0):
        raise ValueError("diagnostic_factor must be positive and finite")
    fs = params["fs"]
    n_bits = params["n_bits"]
    frames, frame_len = frame_audio(audio, n_bits)
    validate_parameters(params, frame_len, use_search and diagnostic_factor is None)
    if diagnostic_factor is not None and diagnostic_factor * params["f4"] >= fs/2:
        raise ValueError("diagnostic frequency band exceeds Nyquist")
    frames_dct = dct(frames, type=2, norm="ortho", axis=1)

    # ① 去同步攻击会把频段错位到 [L·f1,L·f2]/[L·f3,L·f4]，先估计 L。
    #    use_search=False 则固定 L=1，等价于 Phase 1 的固定频段提取。
    L = (float(diagnostic_factor) if diagnostic_factor is not None else
         estimate_scaling_factor(frames_dct, frame_len, params) if use_search else 1.0)

    # ② Recompute both bands using the same estimator as the search.
    if params.get("noise_compensation"):
        power = estimate_noise_power(frames_dct)
        low = band_indices(frame_len, L * params["f1"], L * params["f2"], fs)
        mid = band_indices(frame_len, L * params["f3"], L * params["f4"], fs)
        gamma = params["k"] * band_norms(frames_dct[:, slice(*low)], power).mean()
        features = band_norms(frames_dct[:, slice(*mid)], power)
    else:
        gamma = compute_gamma(frames_dct, params, f_lo=L * params["f1"], f_hi=L * params["f2"])
        features = np.array([band_singular_value(frame, L * params["f3"], L * params["f4"], fs)
                             for frame in frames_dct])
    require_gamma(gamma)
    bits = np.array([decode_qim(value, gamma) for value in features], dtype=np.int64)
    return dict(bits=bits, features=features, estimated_factor=float(L),
                gamma=float(gamma), frame_len=frame_len,
                oracle_diagnostic=diagnostic_factor is not None)


def extract(audio, params, use_search=True):
    """Backward-compatible extraction; diagnostics share the same computation."""
    return extract_diagnostics(audio, params, use_search)["bits"]
