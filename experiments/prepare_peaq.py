"""Copy a user-installed McGill package and fix function-call casing, preserving original."""
import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path


def prepare(source,target):
    source,target=Path(source).resolve(),Path(target).resolve()
    if not (source/"PQevalAudio.m").is_file():
        raise ValueError("source must contain PQevalAudio.m")
    if target==source or source in target.parents:
        raise ValueError("target must be outside source")
    if target.exists():
        raise FileExistsError(target)
    shutil.copytree(source,target)
    lookup={p.stem.lower():p.stem for p in target.rglob("*.m")}
    changes=[]
    for path in sorted(target.rglob("*.m")):
        original=path.read_bytes()
        text=original.decode("utf-8")
        fixed=re.sub(r"\bPQ\w+\b",lambda m:lookup.get(m[0].lower(),m[0]),text)
        if fixed!=text:
            path.write_text(fixed,encoding="utf-8")
            changes.append(dict(path=str(path.relative_to(target)),
                                original_sha256=hashlib.sha256(original).hexdigest(),
                                adapted_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    (target/"compatibility_changes.json").write_text(json.dumps(changes,indent=2),encoding="utf-8")
    return changes


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source");parser.add_argument("target")
    args=parser.parse_args();print(json.dumps(prepare(args.source,args.target),indent=2))
