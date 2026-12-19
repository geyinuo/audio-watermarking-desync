"""Extract a single-cut recording using known payload length and rate."""
import argparse
import numpy as np

from config import PARAMS
from core.crop_recovery import recover_crop
from core.crypto import decrypt, key_stream


def format_payload(result, encrypted):
    bits, valid = result["bits"], result["valid"]
    if encrypted:
        order, _ = key_stream(len(bits))
        bits = decrypt(bits)
        restored = np.empty_like(valid)
        restored[order] = valid
        valid = restored
    return "".join(str(int(bit)) if keep else "?" for bit, keep in zip(bits, valid))


def main():
    from experiments.run_experiments import load_wav

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wav")
    parser.add_argument("--n-bits", type=int, required=True)
    parser.add_argument("--bps", type=float, required=True)
    parser.add_argument("--k", type=float, default=PARAMS["k"])
    parser.add_argument("--encrypted", action="store_true")
    args = parser.parse_args()
    if not np.isfinite(args.bps) or args.bps <= 0:
        parser.error("bps must be positive and finite")
    params = dict(PARAMS, n_bits=args.n_bits, k=args.k)
    try:
        nominal = round(args.n_bits * params["fs"] / args.bps)
        result = recover_crop(load_wav(args.wav, params["fs"]), params, nominal)
    except ValueError as exc:
        parser.error(str(exc))
    print(format_payload(result, args.encrypted))


if __name__ == "__main__":
    main()
