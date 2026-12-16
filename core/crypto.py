"""Paper Eqs.7-10: logistic permutation and XOR, not a modern secure cipher.

Convention: pd[0]=p1; subsequent values follow p=4*a*p*(1-p).
Stable ascending sort resolves ties deterministically. Decryption reverses XOR
before undoing permutation. No claim of cryptographic security is made.
"""
import numpy as np


def _bits(bits):
    values=np.asarray(bits)
    if values.ndim!=1 or not values.size or not np.all(np.isin(values,[0,1])):
        raise ValueError("expected a nonempty one-dimensional binary array")
    return values.astype(np.uint8)


def key_stream(length,a=0.83,p1=0.72):
    if isinstance(length,bool) or not isinstance(length,(int,np.integer)) or length<1:
        raise ValueError("length must be a positive integer")
    if not np.all(np.isfinite([a,p1])) or not 0<a<=1 or not 0<p1<1:
        raise ValueError("a must be in (0,1], p1 in (0,1)")
    sequence=np.empty(length,dtype=np.float64)
    sequence[0]=p1
    for i in range(1,length):
        sequence[i]=4*a*sequence[i-1]*(1-sequence[i-1])
    return np.argsort(sequence,kind="stable"),(sequence>=0.5).astype(np.uint8)


def encrypt(bits,a=0.83,p1=0.72):
    values=_bits(bits)
    order,mask=key_stream(len(values),a,p1)
    return values[order]^mask


def decrypt(ciphertext,a=0.83,p1=0.72):
    values=_bits(ciphertext)
    order,mask=key_stream(len(values),a,p1)
    result=np.empty_like(values)
    result[order]=values^mask
    return result
