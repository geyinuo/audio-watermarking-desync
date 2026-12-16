"""embed / extract 共用的底层工具。

单独开这个文件的原因（很重要）：
嵌入端和解码端必须用**完全一样**的 DCT、频段切法和 Γ 计算，否则哪怕差一个
系数下标，round-trip 的 BER 就不会是 0。把共用逻辑集中在这里，两端都调同一份，
避免"各写一份、写岔了互相怀疑对方有 bug"。
"""
import numpy as np
from scipy.fft import dct, idct


def round_half_up(x):
    """标准四舍五入（.5 进位），QIM 取整专用。

    np.round / Python round 用的是"银行家舍入"（.5 取最近的偶数），
    复现时容易和作者写的不一致。这里显式用 floor(x + 0.5)。
    """
    return np.floor(np.asarray(x, dtype=float) + 0.5)


def band_indices(frame_len, f_lo, f_hi, fs):
    """把 [f_lo, f_hi] Hz 换算成 DCT 系数下标，返回 [start, end) 左闭右开。

    按 scipy DCT-II（type=2）的频率映射：第 k 个系数对应 k·fs/(2N) Hz，
    所以频率 f 对应的下标是 ⌊2N·f/fs⌋（注意分子里的 2）。

    论文式 (14) 使用 N·f/fs。当前默认按物理频率使用 2N·f/fs，
    作者实际使用的下标尚未确认。两种选择的对照见 docs/paper_choices_20261215.md。
    """
    start = int(np.floor(2 * frame_len * f_lo / fs))
    end = int(np.floor(2 * frame_len * f_hi / fs))
    return start, end


def frame_audio(audio, n_frames):
    """把一维音频切成 n_frames 个等长不重叠帧，返回 (frames, frame_len)。

    frame_len = len(audio) // n_frames，尾部放不下的样本丢弃、不参与水印
    （论文就是这么做的）。

    注意是"按帧数切"而不是"按固定帧长切"：解码端用同一个 n_frames 重新切，
    这样即使音频被时间拉伸、长度变了，也能对回相同的帧数（应对去同步攻击的关键）。
    """
    audio = np.asarray(audio, dtype=np.float64)
    if audio.ndim != 1 or audio.size == 0 or not np.all(np.isfinite(audio)):
        raise ValueError("audio must be a nonempty finite mono array")
    if isinstance(n_frames, (bool, np.bool_)) or not isinstance(n_frames, (int, np.integer)) or not 1 <= n_frames <= len(audio):
        raise ValueError("n_bits must be an integer between 1 and audio length")
    frame_len = len(audio) // n_frames
    usable = frame_len * n_frames
    return audio[:usable].reshape(n_frames, frame_len), frame_len


def band_singular_value(frame_dct, f_lo, f_hi, fs):
    """一维频段的"奇异值" = 该频段系数的 2-范数。

    这是本论文最容易绕进去的一个点：矩阵做 SVD 会有 U/Σ/V 三个东西，
    但一维向量只有一个奇异值，它就等于 np.linalg.norm(band)。
    这里不真做 SVD，直接算 norm，快而且数值一致。
    """
    s, e = band_indices(len(frame_dct), f_lo, f_hi, fs)
    return float(np.linalg.norm(frame_dct[s:e]))


def compute_gamma(frames_dct, params, f_lo=None, f_hi=None):
    """全局量化步长 Γ = k · (1/L)·Σ_i Υα_i = k · mean(Υα_i)。

    f_lo / f_hi 默认取 params 的 [f1, f2]；残差搜索找到缩放因子 L 后，
    解码端要用 [L·f1, L·f2] 重算 Γ，此时把缩放后的频率传进来即可。

    论文式 (16) 印为求和。本实现使用均值，属于复现假设。
    求和与均值的幅度和音质对照见 docs/implementation_audit_20261214.md。
    """
    k = params["k"]
    f_lo = params["f1"] if f_lo is None else f_lo
    f_hi = params["f2"] if f_hi is None else f_hi
    total = sum(band_singular_value(fd, f_lo, f_hi, params["fs"])
                for fd in frames_dct)
    return k * total / len(frames_dct)


def nearest_mark(u, gamma, bit):
    """返回 u 到"最近的正奇数倍 Γ/4 标记"。

    由于奇异值非负，标记只能是正数：
      比特 1 → 4k+1 → {Γ/4, 5Γ/4, 9Γ/4, ...}
      比特 0 → 4k+3 → {3Γ/4, 7Γ/4, 11Γ/4, ...}
    嵌入和提取共用这个函数，保证两端标记一致（否则 BER 不为 0）。
    """
    offset = gamma / 4.0 if bit == 1 else 3.0 * gamma / 4.0
    k = int(round_half_up((u - offset) / gamma))
    k = max(0, k)  # 保证标记为正
    return k * gamma + offset


def embedding_mark(u, gamma, bit, mode="nearest"):
    """Quantizer audit; rounded_positive is an explicit interpretation, not verified author code."""
    if mode == "nearest":
        return nearest_mark(u, gamma, bit)
    if mode != "rounded_positive":
        raise ValueError("unknown embedding quantizer")
    if not np.isfinite(u) or u < 0 or not np.isfinite(gamma) or gamma <= 0 or bit not in (0,1):
        raise ValueError("invalid quantizer inputs")
    base = int(round_half_up(u/gamma))
    offset = gamma/4 if bit == 1 else -gamma/4
    if base == 0:
        # Eq.18 literal bit1 branch: 5Gamma/4. For bit0 the literal -Gamma/4
        # violates nonnegative singular values; use next positive bit0 mark.
        return 5*gamma/4 if bit == 1 else 3*gamma/4
    return base*gamma+offset


def validate_parameters(params, frame_len, use_search=False):
    """Reject invalid or unresolvable frequency bands before signal processing."""
    fs, k = params["fs"], params["k"]
    if not np.isfinite(fs) or fs <= 0 or not np.isfinite(k) or k <= 0:
        raise ValueError("fs and k must be positive finite scalars")
    frequencies = [params[key] for key in ("f1","f2","f3","f4")]
    if not np.all(np.isfinite(frequencies)) or not 0 <= frequencies[0] < frequencies[1] < frequencies[2] < frequencies[3] < fs/2:
        raise ValueError("frequency bands must be ordered, nonoverlapping and below Nyquist")
    for low, high in ((frequencies[0],frequencies[1]),(frequencies[2],frequencies[3])):
        begin,end=band_indices(frame_len,low,high,fs)
        if end <= begin:
            raise ValueError("frame too short to resolve watermark bands")
    if use_search:
        lo,hi,step=params["L1"],params["L2"],params["search_step"]
        if not np.all(np.isfinite([lo,hi,step])) or not 0 < lo <= hi or step <= 0:
            raise ValueError("invalid scaling search interval or step")
        if hi*frequencies[3] >= fs/2:
            raise ValueError("search bands exceed Nyquist")


def require_gamma(gamma):
    if not np.isfinite(gamma) or gamma <= np.finfo(np.float64).eps:
        raise ValueError("low-frequency energy is insufficient for watermarking")
