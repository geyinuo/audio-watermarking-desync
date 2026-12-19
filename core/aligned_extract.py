"""Optional duration-aware frame alignment, separate from the paper baseline.

Requires the original sample count as side information, but neither original
samples, attack identity, scaling factor nor target watermark bits.
"""
from numbers import Integral
import numpy as np
from scipy.signal import resample
from .extract import extract_diagnostics


def align_sample_grid(audio, params, original_samples):
    """Preserve fractional frame boundaries by a global coordinate change.

    Integer division after tempo modification accumulates a sub-sample error
    per frame. Resampling to the original sample grid removes this drift.
    Updating the effective sampling rate preserves the physical search bands.
    This assumes uniform duration change; it does not repair deleted segments.
    """
    audio = np.asarray(audio, dtype=float)
    if (isinstance(original_samples, bool) or not isinstance(original_samples, Integral)
            or original_samples < params['n_bits']):
        raise ValueError('original_samples must be an integer at least n_bits')
    if audio.ndim != 1 or not audio.size or not np.isfinite(audio).all():
        raise ValueError('expected finite nonempty mono audio')
    adjusted = dict(params)
    adjusted['fs'] = params['fs'] * original_samples / len(audio)
    aligned = audio if len(audio) == original_samples else resample(audio, original_samples)
    return aligned, adjusted


def extract_aligned(audio, params, original_samples):
    """Decode using duration side information and the ordinary residual search."""
    aligned, adjusted = align_sample_grid(audio, params, original_samples)
    result = extract_diagnostics(aligned, adjusted)
    result['original_samples'] = int(original_samples)
    result['effective_fs'] = adjusted['fs']
    return result
