"""Verify local input CSVs against the reference file manifest without printing data rows."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def verify_inputs(raw_dir=ROOT / "data/raw", manifest=ROOT / "data_manifest.json"):
    expected = json.loads(Path(manifest).read_text())
    verified, issues = [], []
    for item in expected["files"]:
        path = Path(raw_dir) / item["filename"]
        if not path.is_file():
            issues.append(f"Missing: {item['filename']}")
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream)
            next(reader, None)
            count = sum(1 for row in reader if row)
        if digest != item["sha256"] or count != item["rows"]:
            issues.append(f"Different input: {item['filename']} (expected {item['rows']} rows, found {count}; SHA-256 must also match)")
        else:
            verified.append(dict(item))
    if issues:
        raise ValueError("\n".join(issues))
    return verified


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=ROOT / "data/raw")
    parser.add_argument("--manifest", type=Path, default=ROOT / "data_manifest.json")
    args = parser.parse_args()
    try:
        matches = verify_inputs(args.raw_dir, args.manifest)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Input verification FAILED:\n{exc}\n")
    print(f"Input verification PASSED: all {len(matches)} CSV files match the reference hashes and row counts.")
