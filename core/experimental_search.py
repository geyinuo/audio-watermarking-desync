"""Experimental blind gamma/frequency search; not the paper baseline or an oracle.

The correction grid [0.8,1.2] is fixed in advance. Only received samples and
public parameters enter the estimator. This module is not used by extract().
"""
import numpy as np
from scipy.fft import dct
from .common import frame_audio,validate_parameters,band_indices
from .extract import decode_qim


def extract_joint(audio,params):
    frames,n=frame_audio(audio,params["n_bits"])
    validate_parameters(params,n,True)
    spectrum=dct(frames,type=2,norm="ortho",axis=1)
    corrections=np.linspace(0.8,1.2,41)
    candidates=np.arange(params["L1"],params["L2"]+params["search_step"]/2,params["search_step"])
    best=None
    for factor in candidates:
        lo,hi=band_indices(n,factor*params["f1"],factor*params["f2"],params["fs"])
        start,end=band_indices(n,factor*params["f3"],factor*params["f4"],params["fs"])
        if hi<=lo or end<=start:continue
        gamma=params["k"]*np.linalg.norm(spectrum[:,lo:hi],axis=1).mean()
        if not np.isfinite(gamma) or gamma<1e-12:continue
        features=np.linalg.norm(spectrum[:,start:end],axis=1)
        steps=gamma*corrections
        scores=np.abs(np.mod(features[:,None],steps[None,:]/2)-steps[None,:]/4).mean(axis=0)/steps
        index=int(np.argmin(scores))
        if best is None or scores[index]<best["score"]:
            best=dict(factor=float(factor),gamma=float(steps[index]),correction=float(corrections[index]),
                      score=float(scores[index]),features=features)
    if best is None:raise ValueError("no valid joint search candidates")
    best["bits"]=np.array([decode_qim(value,best["gamma"]) for value in best["features"]],dtype=np.int64)
    return best
