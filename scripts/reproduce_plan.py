"""Rebuild the automatic plan from verified inputs in an isolated output directory."""
import argparse
import hashlib
import importlib.metadata
import json
import platform
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.verify_inputs import verify_inputs  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs/reproduction")
    args = parser.parse_args()
    # Check inputs before importing the planner or creating output files.
    from engine.config import load_config
    cfg = load_config()
    try:
        inputs = verify_inputs(ROOT / cfg["data"]["raw_dir"])
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Input verification FAILED:\n{exc}\n")
    from engine.output import get_planner, write_outputs
    destination = args.output_dir.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    # Never read outputs/overrides.json or an existing planner cache.
    print("Inputs verified. Rebuilding all runs without saved decisions; this can take several minutes...", flush=True)
    with tempfile.TemporaryDirectory(prefix="acme-reproduction-") as cache:
        planner = get_planner(cache_dir=Path(cache))
        write_outputs(planner, destination)
    report = json.loads((destination / "accounting_report.json").read_text())
    config = ROOT / "config/thresholds.yaml"
    (destination / "config_used.yaml").write_bytes(config.read_bytes())
    def git(*arguments):
        try:
            return subprocess.check_output(["git", *arguments], cwd=ROOT, text=True, stderr=subprocess.DEVNULL).strip()
        except (OSError, subprocess.CalledProcessError):
            return None
    metadata = {
        "commit": git("rev-parse", "HEAD"),
        "working_tree_status": git("status", "--porcelain"),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "packages": {d.metadata["Name"]: d.version for d in importlib.metadata.distributions()},
        "inputs": inputs,
        "config_sha256": hashlib.sha256(config.read_bytes()).hexdigest(),
        "planning_mode": "automatic, fresh cache, no saved planner decisions",
        "runs_planned": planner.processed + 1,
        "accounting_passed": report["passed"],
        "rule_violations": report["rule_violations"],
    }
    (destination / "reproduction_info.json").write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n")
    print(f"Planned {metadata['runs_planned']} runs -> {destination}")
    print(f"Accounting: {'PASSED' if report['passed'] else 'FAILED'}; rule violations: {report['rule_violations']}")
    return 0 if report["passed"] and report["rule_violations"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
