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

    按论文记录的换算：γ_j = ⌊N·f_j / fs⌋。

    ⚠️ 待核实（Phase 2）：scipy 的 DCT-II 里第 j 个系数实际对应频率 j·fs/(2N)，
    严格换算应是 j = 2N·f/fs，和论文的 N·f/fs 差 2 倍。
    先照论文写；Phase 1 的 round-trip 不受影响（只要两端用同一套下标就是 BER=0），
    但 Phase 2 复现论文 BER 数值时要回头核这一处。
    """
    start = int(np.floor(frame_len * f_lo / fs))
    end = int(np.floor(frame_len * f_hi / fs))
    return start, end


def frame_audio(audio, n_frames):
    """把一维音频切成 n_frames 个等长不重叠帧，返回 (frames, frame_len)。

    frame_len = len(audio) // n_frames，尾部放不下的样本丢弃、不参与水印
    （论文就是这么做的）。

    注意是"按帧数切"而不是"按固定帧长切"：解码端用同一个 n_frames 重新切，
    这样即使音频被时间拉伸、长度变了，也能对回相同的帧数（应对去同步攻击的关键）。
    """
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

    ⚠️ 复现时踩的坑（重要）：论文 Eq.16 原文写作 Γ = Σ_{i=1}^{L} k·Υα_i（求和），
    但"求和"配合 k=0.23 会让 Γ 比中频段奇异值 Υβ 大 1~2 个数量级，
    嵌入把中频段放大十几倍、SNR 掉到 ~1.5dB（灾难性失真）。
    取"平均"后 Γ/Υβ ≈ 0.2~0.4，SNR 才 >20dB，与论文报告的不可感知一致。
    结论：Eq.16 应有 1/L 归一化（很可能 PDF 提取丢失）。此处用平均，Phase 2 对照官方原文复核。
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
