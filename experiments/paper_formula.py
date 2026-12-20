"""Controlled interpretations of the printed equations, not a replacement API.

Every nonliteral choice is explicit. 'literal' permits a negative replacement
diagonal entry as printed in Eq18; its contradiction with the stated SVD
constraint is recorded, rather than silently repaired.
"""
from dataclasses import dataclass,asdict
from decimal import Decimal
import numpy as np
from scipy.fft import dct,idct
from core.common import frame_audio
from core.search import estimate_noise_power, band_norms


@dataclass(frozen=True)
class Interpretation:
    mapping: str = '2N'
    endpoints: str = 'python'
    step: str = 'mean'
    quantizer: str = 'nearest'
    normalized: bool = True

    def __post_init__(self):
        for key,allowed in [('mapping',('N','2N')),('endpoints',('python','matlab')),
                            ('step',('mean','sum')),('quantizer',('nearest','literal','zero_bit0'))]:
            if getattr(self,key) not in allowed:raise ValueError(key)


def indices(width,lo,hi,fs,choice):
    multiplier=2 if choice.mapping=='2N' else 1
    start,stop=np.floor(multiplier*width*np.array([lo,hi])/fs).astype(int)
    if choice.endpoints=='matlab':start-=1
    if start<0 or stop>width or stop<=start:raise ValueError('unresolvable indices')
    return slice(start,stop)


def quantize(values,bits,gamma,mode):
    values,bits=np.broadcast_arrays(np.asarray(values,dtype=float),np.asarray(bits))
    if gamma<=0 or not np.isfinite(gamma) or not np.isin(bits,[0,1]).all():raise ValueError('invalid QIM input')
    if mode=='nearest':
        offset=np.where(bits==1,.25,.75)
        return (np.maximum(0,np.floor(values/gamma-offset+.5))+offset)*gamma
    cells=np.floor(values/gamma+.5)
    offset=np.where(bits==1,.25,-.25)
    if mode=='literal':offset=offset+((cells==0)&(bits==1))
    elif mode=='zero_bit0':offset=offset+((cells==0)&(bits==0))
    else:raise ValueError('quantizer')
    return (cells+offset)*gamma


def decode(values,gamma,mode):
    # Eq22: apply the same Q as the encoder, including its zero-cell branch.
    d0=abs(values-quantize(values,0,gamma,mode))
    d1=abs(values-quantize(values,1,gamma,mode))
    return (d1<=d0).astype(int)


def features(spectrum,p,choice,factor=1.):
    width=spectrum.shape[1]
    low=indices(width,p['f1']*factor,p['f2']*factor,p['fs'],choice)
    mid=indices(width,p['f3']*factor,p['f4']*factor,p['fs'],choice)
    noise_power=p.get('_formula_noise_power',0.)
    low_norm=band_norms(spectrum[:,low],noise_power)
    gamma=p['k']*(low_norm.sum() if choice.step=='sum' else low_norm.mean())
    if gamma<=1e-12:raise ValueError('insufficient low-band energy')
    return band_norms(spectrum[:,mid],noise_power),gamma,mid


def embed_formula(host,bits,p,choice):
    host=np.asarray(host,dtype=float);bits=np.asarray(bits)
    if len(bits)!=p['n_bits']:raise ValueError('bit count mismatch')
    frames,width=frame_audio(host,len(bits));spectrum=dct(frames,norm='ortho',axis=1)
    values,gamma,mid=features(spectrum,p,choice)
    targets=quantize(values,bits,gamma,choice.quantizer)
    block=spectrum[:,mid].copy()
    positive=values>0
    block[positive]*=(targets[positive]/values[positive])[:,None]
    block[~positive]=0;block[~positive,0]=targets[~positive]
    spectrum[:,mid]=block
    marked=host.copy();marked[:width*len(bits)]=idct(spectrum,norm='ortho',axis=1).ravel()
    return marked,dict(gamma=float(gamma),negative_targets=int(np.sum(targets<0)),
                       zero_cells=int(np.sum(np.floor(values/gamma+.5)==0)),**asdict(choice))


def extract_formula(audio,p,choice,*,search=True,noise_compensation=False):
    frames,width=frame_audio(audio,p['n_bits']);spectrum=dct(frames,norm='ortho',axis=1)
    # Optional receiver extension; candidate grid, residual and quantizer stay identical.
    p=dict(p,_formula_noise_power=estimate_noise_power(spectrum) if noise_compensation else 0.)
    lo,hi,step=(Decimal(str(p[key])) for key in ('L1','L2','search_step'))
    grid=[float(lo+i*step) for i in range(int((hi-lo)//step)+1)] if search else [1.]
    best=None
    for factor in grid:
        values,gamma,_=features(spectrum,p,choice,factor)
        residual=float(abs(values%(gamma/2)-gamma/4).sum())
        if choice.normalized:residual/=gamma
        if best is None or residual<best['residual']:
            best=dict(features=values,gamma=gamma,factor=factor,residual=residual)
    best['bits']=decode(best['features'],best['gamma'],choice.quantizer)
    return best
