"""Blind sequence estimation for a three-tap energy-mixing channel.

Experimental extension. The receiver sees magnitudes, gamma and estimated
noise only; no reference bits, original samples or attack factors are used.
"""
import numpy as np
from scipy.linalg import solve_banded
from .extract import decode_qim


def sequence_fit(observed, coupling):
    """Viterbi over three nearby positive QIM lattice points per frame.

    Magnitudes are normalized by gamma. A state stores two neighboring
    candidate indices because each observation depends on three frames.
    """
    y=np.asarray(observed,dtype=float)
    n=len(y)
    if y.ndim!=1 or n<3 or not np.isfinite(y).all() or (y<0).any():
        raise ValueError('expected at least three finite nonnegative magnitudes')
    if not 0<=coupling<.25:
        raise ValueError('coupling must lie in [0, .25)')
    matrix=np.zeros((3,n))
    matrix[0,1:]=coupling
    matrix[2,:-1]=coupling
    matrix[1]=1-2*coupling
    matrix[1,[0,-1]]=1-coupling
    inverse=np.sqrt(np.maximum(0,solve_banded((1,1),matrix,y*y)))
    centers=np.floor(2*inverse).astype(np.int64)
    indices=np.maximum(0,centers[:,None]+np.arange(-1,2))
    marks=indices*.5+.25
    power=marks**2
    predicted=np.sqrt((1-coupling)*power[0,:,None]+coupling*power[1,None,:])
    costs=(predicted-y[0])**2
    back=[]
    for i in range(1,n-1):
        predicted=np.sqrt(coupling*power[i-1,:,None,None]
                          +(1-2*coupling)*power[i,None,:,None]
                          +coupling*power[i+1,None,None,:])
        paths=costs[:,:,None]+(predicted-y[i])**2
        back.append(paths.argmin(axis=0))
        costs=paths.min(axis=0)
    predicted=np.sqrt(coupling*power[-2,:,None]+(1-coupling)*power[-1,None,:])
    costs+=(predicted-y[-1])**2
    previous,current=np.unravel_index(costs.argmin(),costs.shape)
    selected=np.empty(n,dtype=np.int64)
    selected[-2:]=previous,current
    for i in range(n-2,0,-1):
        selected[i-1]=back[i-1][selected[i],selected[i+1]]
    q=marks[np.arange(n),selected]
    forward=q*q
    forward[1:-1]=(1-2*coupling)*q[1:-1]**2+coupling*(q[:-2]**2+q[2:]**2)
    forward[0]=(1-coupling)*q[0]**2+coupling*q[1]**2
    forward[-1]=(1-coupling)*q[-1]**2+coupling*q[-2]**2
    losses=(np.sqrt(forward)-y)**2
    return dict(marks=q,losses=losses,coupling=float(coupling))


def equalize_lattice(result):
    """Compare fixed channel hypotheses using forward-prediction evidence."""
    out=dict(result,equalizer_coupling=0.)
    gamma=result['gamma']
    if (len(result['features'])<32 or result['residual']<1e-8
            or np.sqrt(result['noise_power'])/gamma>=.05):
        return out
    values=result['raw_features']/gamma
    base=sequence_fit(values,0.)
    best=base
    best_cost=base['losses'].sum()
    for coupling in (.05,.1,.15,.2):
        candidate=sequence_fit(values,coupling)
        gain=base['losses']-candidate['losses']
        penalty=2*gain.std()*np.sqrt(len(values))
        cost=candidate['losses'].sum()+penalty
        if cost<best_cost:
            best=candidate
            best_cost=cost
    if best['coupling']:
        out.update(bits=np.array([decode_qim(value,1.) for value in best['marks']],dtype=np.int64),
                   equalizer_coupling=best['coupling'],
                   equalizer_fit=float(best['losses'].mean()))
    return out
