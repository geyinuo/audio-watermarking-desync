"""Experimental received-only affine timing search after band localization.

The original sample count is side information. Timing/model selection never
uses original samples or watermark bits. Kept separate from the paper method.
"""
import numpy as np
from scipy.fft import dct
from scipy.ndimage import spline_filter1d, map_coordinates
from core.aligned_extract import align_sample_grid
from core.common import band_indices, frame_audio
from core.search import band_norms
from core.extract import decode_qim
from core.robust_extract import extract_robust, temporal_candidates


def refine_timing(audio, params, original_samples, *, initial=None):
    base = initial if initial is not None else extract_robust(
        audio, params, original_samples=original_samples, phase_search=True)
    result = dict(base, timing_start=0., timing_drift=0., timing_refined=False)
    if base['residual'] < 1e-8 or np.sqrt(base['noise_power'])/base['gamma'] >= .05:
        return result
    aligned, p = align_sample_grid(audio, params, original_samples)
    n = p['n_bits']
    width = len(aligned)//n
    coordinates = np.arange(len(aligned), dtype=float)
    spline = spline_filter1d(aligned, order=3)
    factor = base['estimated_factor']
    original_loss = abs(base['features']/base['gamma'] % .5-.25)
    fold = (np.arange(n)//16) % 2 == 0
    if min(fold.sum(), (~fold).sum()) < 16:
        return result
    best_score = original_loss.sum()
    # Endpoint drift is measured in watermark frames over the entire record.
    # Bounds are fixed for every attack and source; no attack factor is used.
    for drift in (-.5, -.25, 0., .25, .5):
        scale = 1 + drift*width/max(1, len(aligned)-1)
        effective_fs = p['fs']/scale
        lo, hi = band_indices(width, factor*p['f1'], factor*p['f2'], effective_fs)
        midlo, midhi = band_indices(width, factor*p['f3'], factor*p['f4'], effective_fs)
        for start in (-.25, -.125, 0., .125, .25):
            if start == 0 and drift == 0:
                continue
            warped = map_coordinates(spline, [coordinates*scale+start*width],
                                     order=3, prefilter=False, mode='constant', cval=0.)
            frames, _ = frame_audio(warped, n)
            spectrum = dct(frames, norm='ortho', axis=1)
            gamma = p['k']*band_norms(spectrum[:,lo:hi], base['noise_power']).mean()
            if gamma <= 1e-12:
                continue
            values = band_norms(spectrum[:,midlo:midhi], base['noise_power'])
            for model, features in temporal_candidates(values):
                loss = abs(features/gamma % .5-.25)
                gain = original_loss-loss
                if any(gain[f].mean() <= 2*gain[f].std()/np.sqrt(f.sum())
                       for f in (fold, ~fold)):
                    continue
                penalty = .5*np.sqrt(n/192)*((start/.25)**2+(drift/.5)**2)
                score = loss.sum()+penalty
                if score < best_score:
                    best_score = score
                    result.update(features=features,raw_features=values,gamma=float(gamma),
                                  residual=float(loss.mean()),model=model,
                                  timing_start=start,timing_drift=drift,timing_refined=True,
                                  phase_offset=0)
    if result['timing_refined']:
        result['bits'] = np.array([decode_qim(v,result['gamma']) for v in result['features']],dtype=int)
    return result
