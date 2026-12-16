"""嵌入端：把水印比特嵌进宿主音频（DCT-SVD 域，改进 QIM）。

对应论文 §II-C 与 Algorithm 1。步骤：
① 分帧 → ② DCT → ③ 低频段算全局步长 Γ → ④ 中频段算奇异值 Υ_β
→ ⑤ QIM 量化到 Υ̂ → ⑥ 缩放重建中频段 → ⑦ IDCT → ⑧ 拼回时域
"""
import numpy as np
from scipy.fft import dct, idct

from .common import band_indices, frame_audio, compute_gamma, embedding_mark, validate_parameters, require_gamma


def embed(host, bits, params):
    """嵌入水印，返回水印音频（长度与 host 相同）。

    host : float 一维数组，范围约 [-1, 1]
    bits : 0/1 整数一维数组，长度必须等于 params["n_bits"]
    """
    host = np.asarray(host, dtype=np.float64)
    bits = np.asarray(bits)
    if bits.ndim != 1 or not bits.size or not np.all(np.isin(bits, [0,1])):
        raise ValueError("bits must be a nonempty 1D binary array")
    if len(bits) != params["n_bits"]:
        raise ValueError("bits length must match params n_bits")
    fs = params["fs"]
    n_bits = len(bits)
    frames, frame_len = frame_audio(host, n_bits)               # ① 分帧

    validate_parameters(params, frame_len)

    # ② DCT-II，正交归一化。norm="ortho" 必须和 extract 端完全一致。
    frames_dct = dct(frames, type=2, norm="ortho", axis=1)

    # ③ 全局步长 Γ：用**宿主**所有帧的低频奇异值算，嵌入前一次性算好。
    gamma = compute_gamma(frames_dct, params)
    require_gamma(gamma)

    s3, e3 = band_indices(frame_len, params["f3"], params["f4"], fs)

    for i in range(n_bits):
        frame_dct = frames_dct[i].copy()          # copy：别改到共享数据
        mid = frame_dct[s3:e3]                    # 中频段 [f3, f4]
        u_beta = float(np.linalg.norm(mid))       # ④ 中频段奇异值 Υ_β

        bit = int(bits[i])
        # ⑤ 改进 QIM：把 Υβ 挪到最近的、正确比特类型的正标记上（见 common.nearest_mark）。
        # 比特 0 → 4k+3，比特 1 → 4k+1，都是正的奇数倍 Γ/4（奇异值非负，不能取负标记）。
        u_hat = embedding_mark(u_beta, gamma, bit, params.get("embedding_quantizer", "nearest"))

        # ⑥ 把奇异值从 Υ_β 改成 Υ̂。一维 SVD 的奇异值就是范数，
        # 所以"改奇异值" = 把整个中频段系数按比例缩放 Υ̂ / Υ_β。
        if u_beta == 0:
            # A zero vector has no unique singular direction. Use the first basis
            # vector deterministically, with norm equal to the quantized mark.
            mid = np.zeros_like(mid)
            mid[0] = u_hat
        else:
            mid = mid * (u_hat / u_beta)
        frame_dct[s3:e3] = mid
        frames_dct[i] = frame_dct

    # ⑦ 逆 DCT 回时域，⑧ 拼回原位；尾部没参与水印的样本原样保留。
    watermarked = idct(frames_dct, type=2, norm="ortho", axis=1).reshape(-1)
    out = host.copy()
    out[: len(watermarked)] = watermarked
    return out
