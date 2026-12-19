"""Experimental weighted perturbation with exactly the same QIM norm marks.

Unlike the paper's SVD reconstruction, this changes the direction of the
mid-band vector. It is an extension, not an interpretation of the paper.
All weights are calculated at the encoder from the host spectrum only.
"""
import numpy as np
from scipy.fft import dct,idct
from scipy.ndimage import gaussian_filter1d
from core.common import frame_audio,validate_parameters,compute_gamma,require_gamma,band_indices,embedding_mark


def embed_weighted(host,bits,params):
    host=np.asarray(host,dtype=float)
    bits=np.asarray(bits)
    if bits.ndim!=1 or len(bits)!=params['n_bits'] or not np.isin(bits,[0,1]).all():
        raise ValueError('invalid bits')
    frames,width=frame_audio(host,len(bits))
    validate_parameters(params,width)
    spectrum=dct(frames,norm='ortho',axis=1)
    gamma=compute_gamma(spectrum,params);require_gamma(gamma)
    start,stop=band_indices(width,params['f3'],params['f4'],params['fs'])
    mid=spectrum[:,start:stop].copy()
    norms=np.linalg.norm(mid,axis=1)
    target=np.array([embedding_mark(v,gamma,int(b),params.get('embedding_quantizer','nearest'))
                     for v,b in zip(norms,bits)])
    # Smooth powers so neighboring coefficients share a masking budget.
    weights=gaussian_filter1d(mid**2,sigma=2,axis=1,mode='nearest')
    weights+=np.maximum(weights.mean(axis=1,keepdims=True)*.01,1e-20)
    weights/=weights.max(axis=1,keepdims=True)
    lower=np.where(target>=norms,-1+1e-12,0.)
    upper=np.where(target>=norms,0.,1.)
    for _ in range(60):
        trial=mid/(1+upper[:,None]*weights)
        needs_larger=np.linalg.norm(trial,axis=1)>target
        if not needs_larger.any():break
        upper[needs_larger]*=2
    for _ in range(65):
        value=(lower+upper)/2
        trial=mid/(1+value[:,None]*weights)
        high=np.linalg.norm(trial,axis=1)>target
        lower=np.where(high,value,lower)
        upper=np.where(high,upper,value)
    adjusted=mid/(1+((lower+upper)/2)[:,None]*weights)
    # A numerically empty band has no useful spectral masking shape. Avoid
    # an ill-conditioned root next to -1 and use the original SVD direction.
    tiny=(norms>0)&(norms<target*1e-8)
    adjusted[tiny]=mid[tiny]*(target[tiny]/norms[tiny])[:,None]
    zero=norms==0
    adjusted[zero]=0
    adjusted[zero,0]=target[zero]
    actual=np.linalg.norm(adjusted,axis=1)
    if not np.allclose(actual,target,rtol=1e-9,atol=1e-12):
        raise ValueError('weighted reconstruction failed to reach QIM mark')
    spectrum[:,start:stop]=adjusted
    result=host.copy()
    result[:len(bits)*width]=idct(spectrum,norm='ortho',axis=1).ravel()
    return result
