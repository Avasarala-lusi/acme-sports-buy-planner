"""Prepare a container image: build the plan and put the saved optimizer comparison in place.

The optimizer takes 15 to 25 minutes, so its result is stored in data/demo/ with a fingerprint of the
code, settings and data that produced it. The build stops if the fingerprint no longer matches.

    python scripts/prepare_demo.py          # during the image build
    python scripts/prepare_demo.py --save   # after changing the engine: store this machine's result
"""
import argparse
import hashlib
import json
import pickle
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from api import demo  # noqa: E402
from engine import benchmark, forecast  # noqa: E402
from engine.config import load_config  # noqa: E402
from engine.output import _config_hash, get_planner  # noqa: E402

SAVED = ROOT / "data" / "demo" / "optimizer_results.json"


def fingerprint() -> str:
    h = hashlib.sha256(json.dumps(load_config(), sort_keys=True, default=str).encode())
    for f in [*sorted((ROOT / "engine").rglob("*.py")), *sorted((ROOT / "data" / "raw").glob("*.csv"))]:
        h.update(f.relative_to(ROOT).as_posix().encode() + f.read_bytes())
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--save", action="store_true")
    args = ap.parse_args()
    cfg = load_config()
    cache = ROOT / cfg["data"]["output_dir"] / f"rolling_network_v2_{_config_hash(cfg)}.json"
    if args.save:
        results = benchmark.cached_network_results(get_planner())
        SAVED.parent.mkdir(parents=True, exist_ok=True)
        SAVED.write_text(json.dumps({"fingerprint": fingerprint(), "results": results}))
        print(f"Saved {SAVED.relative_to(ROOT)}")
        return
    saved = json.loads(SAVED.read_text())
    if saved["fingerprint"] != fingerprint():
        raise SystemExit("The engine, settings or data changed since the optimizer result was saved. Run: python scripts/prepare_demo.py --save")
    planner = get_planner()
    cache.write_text(json.dumps(saved["results"]))
    forecast.cached_backtest(planner)
    demo.checkpoint_file().write_bytes(pickle.dumps(demo.build_checkpoints(planner)))
    print("Demo data is ready")


if __name__ == "__main__":
    main()
