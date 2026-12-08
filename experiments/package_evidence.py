"""Package measured evidence without music or third-party dependencies; CSV source paths remain."""
import argparse
import hashlib
import json
import zipfile
from pathlib import Path

BATCHES=("music_first_20261124","music_grid_20261124","paper_settings_20261125","table3_20261203")


def package(root,output):
    root,output=Path(root).resolve(),Path(output).resolve()
    results=root/"results"
    selected=[]
    for batch in BATCHES:
        folder=results/batch
        if not (folder/"run/batch.json").is_file():
            raise ValueError(f"missing completed batch: {batch}")
        jobs=json.loads((folder/"run/batch.json").read_text(encoding="utf-8"))
        if not jobs or any(j.get("status")!="passed" for j in jobs):
            raise ValueError(f"incomplete batch: {batch}")
        # CSVs are the measured evidence; their source fields may contain local paths.
        selected += list(folder.rglob("*.csv")) + list(folder.rglob("*.png"))
    required = [results/"music_quality_grid_20261125/quality_summary.csv",
                results/"tradeoff_20261203_final/tradeoff.csv",
                results/"tradeoff_20261203_final/tradeoff.png"]
    for path in required:
        if not path.is_file():
            raise ValueError(f"missing quality/tradeoff evidence: {path}")
    selected += required
    docs=["b_handoff.md","music_results.md","paper_settings_results.md","quality_results.md","b_report_material.md"]
    selected += [root/"docs"/name for name in docs]
    payload={}
    for path in sorted(set(selected)):
        if not path.is_file() or not path.resolve().is_relative_to(root):
            raise ValueError(f"invalid evidence path: {path}")
        name=path.relative_to(root).as_posix()
        payload[name]=path.read_bytes()
    metadata=dict(files={name:hashlib.sha256(data).hexdigest() for name,data in payload.items()},
                  note="One music excerpt. BER: repeated trials; ODG grid: seed42 only. CSV source paths retained for traceability. No audio or third-party code included.")
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open("xb") as stream:
        with zipfile.ZipFile(stream,"w",compression=zipfile.ZIP_DEFLATED) as archive:
            for name,data in payload.items():archive.writestr(name,data)
            archive.writestr("evidence_manifest.json",json.dumps(metadata,indent=2))
    return len(payload)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    print(f"Packaged {package(Path(__file__).resolve().parents[1],args.output)} files")
