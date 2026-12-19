"""Optional single-deletion recovery with nominal original sample count.

Assumes unchanged pitch and speed. Missing bits are erasures, never recovered
from a reference. This extension is separate from the paper decoder.
"""
import numpy as np
from scipy.fft import dct
from scipy.optimize import minimize_scalar

from .common import band_indices, validate_parameters, require_gamma
from .extract import decode_qim


class AmbiguousSplice(ValueError):
    """No distinguishable broken frame on an aligned grid."""


def recover_crop(audio, params, original_samples, *, refine=True):
    """Align intact prefix/suffix frames. Return ciphertext bits and validity mask."""
    x = np.asarray(audio, dtype=float)
    n = params["n_bits"]
    if type(original_samples) is not int or type(n) is not int or n <= 0:
        raise ValueError("expected integer sample and bit counts")
    if x.ndim != 1 or not np.isfinite(x).all() or not 0 < x.size < original_samples:
        raise ValueError("expected a shortened finite mono recording")
    width, tail = divmod(original_samples, n)
    validate_parameters(params, width)
    # Eq. 11 leaves tail samples untouched. Assume the cut precedes this tail.
    count, remainder = divmod(x.size - tail, width)
    if count < 4:
        raise ValueError("too few intact frames")
    left = x[:count * width].reshape(count, width)
    right = x[remainder:remainder + count * width].reshape(count, width)
    spectrum = dct(np.stack((left, right)), norm="ortho", axis=-1)

    def norms(lo, hi):
        start, stop = band_indices(width, params[lo], params[hi], params["fs"])
        return np.linalg.norm(spectrum[:, :, start:stop], axis=-1)

    initial = params["k"] * norms("f1", "f2").mean()
    require_gamma(initial)
    features = norms("f3", "f4")
    # Every candidate split uses the same number of frames. For a whole-frame
    # deletion the two grids coincide, so omit the single spliced frame.
    skip = int(remainder == 0)
    def candidate(gamma):
        losses = np.abs((features / gamma) % 0.5 - 0.25)
        prefix = np.r_[0., losses[0].cumsum()]
        suffix = np.r_[losses[1, ::-1].cumsum()[::-1], 0.]
        scores = prefix[:count + 1 - skip] + suffix[skip:]
        split = int(scores.argmin())
        return (float(scores[split]), split, float(gamma))

    # Cropping an energetic passage can move the retained low-band mean by
    # more than 25%; retain fine spacing while covering that missing energy.
    # Nonnegative energy in removed frames limits how far below the retained
    # mean the original mean can lie. Leave a margin for the two trial grids.
    # Avoid unnecessarily admitting odd-subharmonic QIM lattice aliases.
    lower = max(.5, len(x)/original_samples-.1)
    grid = (initial*np.linspace(lower,2.,int(np.ceil((2-lower)/.0025))+1)
            if refine else initial*np.linspace(.75,1.25,201))
    coarse = [candidate(gamma) for gamma in grid]
    best = min(coarse)
    if refine:
        # A tiny global step error accumulates at high lattice indices and can
        # make an intact frame look more damaged than the true splice. Refine
        # multiple promising basins using received features only.
        half_width = initial * 0.0025
        for _, _, gamma in sorted(coarse)[:12]:
            result = minimize_scalar(lambda value: candidate(value)[0],
                                     bounds=(max(grid[0], gamma-half_width),
                                             min(grid[-1], gamma+half_width)),
                                     method='bounded',
                                     options={'xatol': initial*1e-11})
            best = min(best, candidate(result.x))
    score, split, gamma = best
    if skip:
        # Exact boundary cuts leave no identifiable spliced frame.
        residual = abs((features[0, split] / gamma) % 0.5 - 0.25)
        if residual <= max(1e-6, 3 * score / (count - 1)):
            raise AmbiguousSplice("ambiguous splice location")
    end = n - (count - split - skip)
    valid = np.ones(n, dtype=bool)
    valid[split:end] = False
    values = np.r_[features[0, :split], features[1, split + skip:]]
    bits = np.zeros(n, dtype=np.int64)
    bits[valid] = [decode_qim(v, gamma) for v in values]
    if refine and remainder:
        # A cut can partially intersect both endpoint frames. When its size
        # is not a whole number of frames, the first suffix or last prefix
        # frame may still contain a splice. Do not label that bit recovered.
        losses = abs((values/gamma) % .5-.25)
        threshold = max(1e-6, 10*float(np.median(losses)))
        if split and losses[split-1] > threshold:
            valid[split-1] = False
            split -= 1
        suffix_index = len(values)-(n-end)
        if end<n and losses[suffix_index] > threshold:
            valid[end] = False
            end += 1
    return dict(bits=bits, valid=valid, gap_start=split, gap_end=end, gamma=float(gamma),
                residual=float(score / max(1, count-skip)))
