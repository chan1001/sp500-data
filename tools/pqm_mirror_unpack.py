"""Extract only named data inputs from the PQM release mirror, checking manifest hashes."""
import hashlib
import json
import shutil
import sys
from pathlib import Path
from zipfile import ZipFile

FILES = {
    "prices.parquet": "data/prices.parquet",
    "membership_intervals.parquet": "data/universe/membership_intervals.parquet",
    "recycled_tickers.csv": "data/recycled_tickers.csv",
    "no_trade_days.csv": "data/no_trade_days.csv",
    "exit_gaps.csv": "data/exit_gaps.csv",
}
REQUIRED = {"prices.parquet", "membership_intervals.parquet"}

def unpack(archive, work, report):
    work, report = Path(work), Path(report)
    report.mkdir(parents=True, exist_ok=True)
    with ZipFile(archive) as z:
        if len(z.namelist()) != len(set(z.namelist())):
            raise ValueError("duplicate archive paths")
        manifest = json.loads(z.read("manifest.json"))
        if manifest["source_repository"] != "Johnbrick123/sp500-data" or manifest["source_release_tag"] != "data":
            raise ValueError("unexpected source")
        rows = manifest["files"]
        declared = {r["name"]: r for r in rows}
        if len(rows) != len(declared) or not REQUIRED <= declared.keys():
            raise ValueError("missing or duplicate manifest inputs")
        verified = []
        for name, rel in FILES.items():
            if name not in declared:
                continue
            item = declared[name]
            info = z.getinfo("assets/" + name)
            if info.file_size != item["size"]:
                raise ValueError("size mismatch: " + name)
            target = work / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            h = hashlib.sha256()
            with z.open(info) as src, target.open("wb") as dst:
                for block in iter(lambda: src.read(1024 * 1024), b""):
                    h.update(block)
                    dst.write(block)
            if h.hexdigest() != item["sha256"]:
                target.unlink()
                raise ValueError("SHA256 mismatch: " + name)
            verified.append({"name": name, "sha256": h.hexdigest(), "bytes": info.file_size})
        (report / "mirror-manifest.json").write_text(json.dumps(manifest, indent=2))
        (report / "mirror-verified.json").write_text(json.dumps(verified, indent=2))
        print(json.dumps({"status": "VERIFIED_SELECTED_FILES", "files": verified}, indent=2))

if __name__ == "__main__":
    unpack(*sys.argv[1:])
