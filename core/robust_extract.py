"""Experimental receiver extensions; the paper baseline remains extract().

Uses received samples and public parameters only. Optional original_samples
is duration side information. No original audio, attack truth or bits enter
model selection. Noise subtraction assumes white noise and little host energy
near Nyquist; temporal deconvolution assumes mild neighboring-frame mixing.
"""
import numpy as np
from numbers import Integral
from scipy.fft import dct
from scipy.linalg import solve_banded
from .aligned_extract import align_sample_grid
from .common import band_indices, frame_audio, validate_parameters
from .extract import decode_qim
from .search import estimate_noise_power, band_norms, scaling_residuals


def temporal_candidates(values):
    yield 'raw', values
    if len(values) < 3:
        return
    contrast = values.copy()
    contrast[1:-1] = np.maximum(0, values[1:-1] + .2*(values[1:-1]-(values[:-2]+values[2:])/2))
    yield 'norm_contrast', contrast
    # Squared norms represent energy. Undo a symmetric three-tap mixture;
    # endpoint rows preserve constants and conserve total energy.
    n = len(values)
    for coupling in (.05, .10, .15, .20):
        matrix = np.zeros((3,n))
        matrix[0,1:] = coupling
        matrix[2,:-1] = coupling
        matrix[1] = 1 - 2*coupling
        matrix[1,[0,-1]] = 1-coupling
        energy = values**2
        restored = solve_banded((1,1), matrix, energy)
        yield f'energy_inverse_{coupling}', np.sqrt(np.maximum(restored, 0))


def calibrate_features(result, *, allow_offset=True, cross_validate=True):
    """Experimental small affine lattice calibration after band localization.

    A received-only two-parameter fit. Bounds and penalties are fixed, and a
    candidate needs a paired residual improvement beyond two standard errors.
    Alternating blocks must independently support the correction; this is a
    conservative model-selection heuristic, not a calibrated statistical test.
    Does not alter candidate frequency or use the original watermark.
    """
    out=dict(result,calibration_gain=1.,calibration_offset=0.)
    gamma=result['gamma']
    if (len(result['features'])<32 or result['residual']<1e-8
            or np.sqrt(result['noise_power'])/gamma>=.05):
        return out
    values=result['features']/gamma
    original_loss=abs(values % .5-.25)
    gains=np.linspace(.92,1.08,81)
    offsets=np.linspace(-.08,.08,17) if allow_offset else np.array([0.])
    gain_grid,offset_grid=np.meshgrid(gains,offsets,indexing='ij')
    gain_grid,offset_grid=gain_grid.ravel(),offset_grid.ravel()
    adjusted=np.maximum(0,values[:,None]*gain_grid+offset_grid)
    losses=abs(adjusted % .5-.25)
    improvement=original_loss[:,None]-losses
    accepted=improvement.mean(axis=0)>2*improvement.std(axis=0)/np.sqrt(len(values))
    penalty=.5*np.sqrt(len(values)/192)*(((gain_grid-1)/.08)**2+(offset_grid/.08)**2)
    scores=losses.sum(axis=0)+penalty
    scores[~accepted]=np.inf
    index=int(np.argmin(scores))
    if cross_validate:
        fold=(np.arange(len(values))//16)%2==0
        fitted=[]
        for train in (fold,~fold):
            test=~train
            if train.sum()<16 or test.sum()<16:return out
            train_scores=losses[train].sum(axis=0)+penalty*np.sqrt(train.sum()/len(values))
            chosen=int(np.argmin(train_scores))
            gain=improvement[test,chosen]
            if gain.mean()<=2*gain.std()/np.sqrt(test.sum()):return out
            fitted.append((gain_grid[chosen],offset_grid[chosen]))
        if abs(fitted[0][0]-fitted[1][0])>.02 or abs(fitted[0][1]-fitted[1][1])>.02:
            return out
        gain,offset=np.mean(fitted,axis=0)
        features=np.maximum(0,values*gain+offset)*gamma
        out.update(features=features,calibration_gain=float(gain),calibration_offset=float(offset),
                   residual=float(np.mean(abs((features/gamma) % .5-.25))),
                   bits=np.array([decode_qim(v,gamma) for v in features],dtype=np.int64))
        return out
    if scores[index]<original_loss.sum():
        features=adjusted[:,index]*gamma
        out.update(features=features,calibration_gain=float(gain_grid[index]),
                   calibration_offset=float(offset_grid[index]),
                   residual=float(losses[:,index].mean()),
                   bits=np.array([decode_qim(v,gamma) for v in features],dtype=np.int64))
    return out


def extract_robust(audio, params, *, original_samples=None, noise=True,
                   refine_gamma=False, temporal=True, phase_search=False,
                   encoded_bands=False):
    """Return bits plus the selected, auditable signal-only model."""
    if original_samples is not None and (isinstance(original_samples,bool)
            or not isinstance(original_samples,Integral) or original_samples<params['n_bits']):
        raise ValueError('original_samples must be an integer at least n_bits')
    received = np.asarray(audio, dtype=float)
    initial_frames, initial_width = frame_audio(received, params['n_bits'])
    initial_spectrum = dct(initial_frames, norm='ortho', axis=1)
    noise_power = estimate_noise_power(initial_spectrum) if noise else 0.
    p = dict(params, noise_compensation=False)
    if encoded_bands:
        if original_samples is None:
            raise ValueError('encoded band edges need original sample count')
        original_width=original_samples//p['n_bits']
        for low,high in (('f1','f2'),('f3','f4')):
            start,stop=band_indices(original_width,p[low],p[high],p['fs'])
            p[low]=float(np.nextafter(start*p['fs']/(2*original_width),np.inf))
            p[high]=float(np.nextafter(stop*p['fs']/(2*original_width),np.inf))
    if original_samples is not None and len(received) != original_samples:
        received, p = align_sample_grid(received, p, original_samples)
        noise_power *= original_samples / len(audio)
        frames, width = frame_audio(received, p['n_bits'])
        spectrum = dct(frames, norm='ortho', axis=1)
    else:
        width, spectrum = initial_width, initial_spectrum
    validate_parameters(p, width, True)
    profile = scaling_residuals(spectrum, width, p)
    exact = min(profile, key=lambda row:row['residual'])
    if exact['residual']/len(spectrum) < 1e-8:
        noise_power = 0.
        profile = [exact]
    best = None
    for row in profile:
        factor = row['factor']
        start, stop = band_indices(width, factor*p['f1'], factor*p['f2'], p['fs'])
        gamma = p['k']*band_norms(spectrum[:,start:stop], noise_power).mean()
        start, stop = band_indices(width, factor*p['f3'], factor*p['f4'], p['fs'])
        values = band_norms(spectrum[:,start:stop], noise_power)
        if not np.isfinite(gamma) or gamma <= 1e-12:
            continue
        relative_noise = np.sqrt(noise_power)/gamma
        corrections = np.linspace(.9,1.1,41) if refine_gamma and relative_noise>.01 else np.array([1.])
        variants = temporal_candidates(values) if temporal and relative_noise<.05 else [('raw',values)]
        steps = gamma*corrections
        raw_losses = abs(np.mod(values[:,None]/steps[None,:], .5)-.25)
        for model, features in variants:
            losses = abs(np.mod(features[:,None]/steps[None,:], .5)-.25)
            scores = losses.sum(axis=0)
            scores += np.sqrt(len(values)/192)*(2*np.log2(factor))**2
            scores += .5*np.sqrt(len(values)/192)*((corrections-1)/.05)**2
            if model != 'raw':
                gain = raw_losses-losses
                accepted = gain.mean(axis=0)>2*gain.std(axis=0)/np.sqrt(len(values))
                scores[~accepted] = np.inf
            selected = int(np.argmin(scores))
            candidate = float(scores[selected])
            if best is None or candidate<best['score']:
                step = float(steps[selected])
                best = dict(score=candidate, estimated_factor=float(factor), gamma=step,
                            gamma_correction=float(corrections[selected]), model=model,
                            noise_power=float(noise_power), features=features, raw_features=values)
    if best is None:
        raise ValueError('no valid robust extraction candidate')
    # Candidate selection needs only the fingerprint. Decode once after the
    # winning band/model has been chosen, not at every intermediate minimum.
    best['bits']=np.array([decode_qim(v,best['gamma']) for v in best['features']],dtype=np.int64)
    best['residual'] = float(np.mean(abs(np.mod(best['features']/best['gamma'],.5)-.25)))
    best['phase_offset'] = 0
    if (phase_search and best['residual']>1e-8
            and np.sqrt(noise_power)/best['gamma']<.05):
        # Blind global timing refinement after duration alignment. Do not use
        # circular shifts: samples crossing a recording boundary are lost.
        for fraction in (-.125,-.0625,.0625,.125):
            offset=int(round(width*fraction))
            if not offset:continue
            shifted=np.zeros_like(received)
            if offset>0:shifted[:-offset]=received[offset:]
            else:shifted[-offset:]=received[:offset]
            trial=extract_robust(shifted,p,noise=noise,refine_gamma=refine_gamma,
                                 temporal=temporal,phase_search=False)
            trial['score'] += np.sqrt(len(spectrum)/192)*(fraction/.125)**2
            if trial['score']<best['score']:
                trial['phase_offset']=offset
                best=trial
    return best


def recover_watermark(audio, params, *, original_samples=None, mode='auto', phase_search=False,
                      calibrate=False):
    """Unified optional receiver with explicit erasures for one continuous cut.

    Auto accepts a cut only when its lattice fingerprint is both strong and
    better than uniform-time recovery, after charging for missing frames.
    This receiver is an extension, not the closed-source authors' algorithm.
    """
    from .crop_recovery import recover_crop, AmbiguousSplice
    if mode not in ('auto','uniform','crop'):
        raise ValueError('mode must be auto, uniform or crop')
    if mode=='crop':
        if original_samples is None:
            raise ValueError('crop recovery needs the original sample count')
        result=recover_crop(audio,params,original_samples)
        result.update(method='single_cut',oracle_diagnostic=False)
        return result
    result=extract_robust(audio,params,original_samples=original_samples,phase_search=phase_search)
    result.update(valid=np.ones(params['n_bits'],dtype=bool),method='uniform',oracle_diagnostic=False)
    if mode=='auto' and original_samples is not None and len(audio)<original_samples:
        try:
            crop=recover_crop(audio,params,original_samples)
        except (AmbiguousSplice,ValueError):
            crop=None
        if crop is not None:
            missing=1-crop['valid'].mean()
            if crop['residual']<.01 and crop['residual']+.125*missing<result['residual']:
                crop.update(method='single_cut',oracle_diagnostic=False)
                return crop
    return calibrate_features(result,allow_offset=False) if calibrate else result
