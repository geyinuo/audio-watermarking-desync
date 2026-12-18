"""Blind experimental decoders shared by batch experiments and the web demo."""
import numpy as np
from scipy.fft import dct

from core.common import frame_audio, band_indices
from core.extract import decode_qim
from core.search import band_norms, estimate_noise_power, scaling_residuals


def temporal_features(values, gamma):
    """Optional adjacent-frame compensation, selected only by Eq. 28.

    A time stretcher may mix neighboring frames. Compare the original profile
    with a mild local contrast increase. Keep the endpoints and prefer raw
    values on ties. The choice is made once per band, never from target bits.
    """
    adjusted = values.copy()
    neighbors = (values[:-2] + values[2:]) / 2
    adjusted[1:-1] = np.maximum(0, values[1:-1] + 0.2 * (values[1:-1] - neighbors))

    def loss(x):
        return np.abs(np.mod(x, gamma / 2) - gamma / 4)

    # Conservative heuristic, not a statistical test: adjacent frames can
    # correlate. Ignore small reductions compared to frame-to-frame scatter.
    gain = loss(values) - loss(adjusted)
    threshold = 2 * gain.std() / np.sqrt(len(gain))
    return adjusted if gain.mean() > threshold else values


def location_cost(factor, n):
    """Soft preference for modest pitch shifts, independent of target bits.

    A uniform normalized distance in [0, 1/4] has variance 1/192.
    Charge one reference standard deviation of the sum per half-octave
    squared. This is a scale heuristic, not a statistical confidence bound.
    """
    return np.sqrt(n / 192) * (2 * np.log2(factor)) ** 2


def extract_temporal(received, params):
    return temporal_variants(received, params)["adjusted"]


def imbalance_cost(values, gamma):
    """Only for random payloads. Suppress nearly constant decoded bands."""
    n = len(values)
    ones = np.count_nonzero(np.remainder(values, gamma) < gamma / 2)
    excess = max(0., abs(2 * ones - n) - 2 * np.sqrt(n))
    return excess ** 2 / (4 * n)


def temporal_variants(received, params):
    """Experimental decoder for the unmodified paper reproduction encoder."""
    frames, width = frame_audio(received, params["n_bits"])
    spectrum = dct(frames, norm="ortho", axis=1)
    power = estimate_noise_power(spectrum) if params.get('noise_compensation') else 0.0
    best = {}
    for row in scaling_residuals(spectrum, width, params):
        factor, gamma = row["factor"], row["gamma"]
        start, stop = band_indices(width, factor * params["f3"], factor * params["f4"], params["fs"])
        raw = band_norms(spectrum[:, start:stop], power)
        values = temporal_features(raw, gamma)
        score = np.abs(np.mod(values, gamma / 2) - gamma / 4).sum() / gamma
        for key, cost in (("adjusted", score),
                          ("localized", score + location_cost(factor, len(values)))):
            if key not in best or cost < best[key][0]:
                best[key] = cost, values, factor, gamma
        cost = score + location_cost(factor, len(values)) + imbalance_cost(values, gamma)
        if "balanced" not in best or cost < best["balanced"][0]:
            best["balanced"] = cost, values, factor, gamma
    return {key: dict(bits=np.array([decode_qim(v, gamma) for v in values]),
                      estimated_factor=factor)
            for key, (_, values, factor, gamma) in best.items()}
