"""实验指标；BER 返回比例，SNR 返回 dB。"""
import numpy as np


def _pair(a, b):
    a, b = np.asarray(a), np.asarray(b)
    if a.ndim != 1 or a.size == 0 or a.shape != b.shape:
        raise ValueError("inputs must be nonempty, equal-length 1D arrays")
    if not np.all(np.isfinite(a)) or not np.all(np.isfinite(b)):
        raise ValueError("inputs must be finite")
    return a, b


def ber(bits1, bits2):
    a, b = _pair(bits1, bits2)
    if not np.all(np.isin(a, [0, 1])) or not np.all(np.isin(b, [0, 1])):
        raise ValueError("bits must be 0 or 1")
    return float(np.mean(a != b))


def snr(host, watermarked):
    a, b = _pair(host, watermarked)
    a, b = a.astype(np.float64), b.astype(np.float64)
    signal, noise = np.sum(a*a), np.sum((a-b)**2)
    if noise == 0:
        return float("inf")
    if signal == 0:
        return float("-inf")
    return float(10 * np.log10(signal / noise))
