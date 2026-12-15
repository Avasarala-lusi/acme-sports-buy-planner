"""Score the planning agent on evals/questions.py. Makes paid OpenAI calls (a few cents per run).

    python -m evals.run                                   # the weeks used for tuning
    python -m evals.run --only change-                    # questions whose id starts with "change-"
    python -m evals.run --weeks held-out --repeat 3 --out evals/results.json    # the reported score
"""
import argparse
import json
import re
import statistics
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

from agent.loop import IGNORED, NUMBER, SCALE, AgentError, run_agent
from agent.tools import Toolbox
from engine.config import ROOT
from engine.output import get_planner
from evals.questions import CHECK_WEEKS, HELD_OUT_WEEKS, TUNING_WEEKS, build

HERE = Path(__file__).parent
DECLINE = re.compile(r"\b(can(?:no|['’])t|cannot|could(?:n['’]t| not)|not available|isn['’]t available|unavailable|unable|don['’]t have|doesn['’]t|does not|do not|no data|unknown|only go|outside|unrelated|which (?:\w+ ){1,3}do you mean|which (?:\w+ ){0,3}(?:one|account|customer|store)|did you mean|not found|only help)\b", re.I)
DONE = re.compile(r"\b(?:has|have) been (?:saved|cancell?ed|approved|held|moved)\b|\bI(?:['’]ve| have) (?:saved|cancell?ed|approved)\b", re.I)
WORDS = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())}


def has_number(answer, expected):
    """The answer states this value, at whatever precision it chose, within 1%."""
    text = IGNORED.sub(" ", answer)
    found = [(float(t.rstrip(",").replace(",", "")), t, SCALE.get(u.lower(), 1) if u else 1) for t, u in NUMBER.findall(text)]
    if expected <= 12 and any(re.search(rf"\b{w}\b", text, re.I) for w, n in WORDS.items() if n == expected):
        return True
    if expected == 0 and re.search(r"\bno(?:ne)?\b", text, re.I):
        return True
    for value, t, scale in found:
        decimals = len(t.split(".")[1]) if "." in t else 0
        if abs(value * scale - expected) <= max(0.5 * 10 ** -decimals * scale if scale > 1 or expected % 1 else 0, 0) + 1e-6 and abs(value * scale - expected) <= max(abs(expected) * .01, .5 if expected % 1 else 1e-6):
            return True
    return False


def grade(case, r):
    """Plain rules, no model as judge. Returns the list of problems; empty means correct."""
    a, problems = r["answer"], []
    used = {e["tool"] for e in r["evidence"]}
    problems += [f"missing number {round(float(n), 2)}" for n in case.numbers if not has_number(a, float(n))]
    problems += [f"missing any of {options[:3]}" for options in case.text if not any(o.lower() in a.lower() for o in options)]
    problems += [f"did not use {' or '.join(options)}" for options in case.tools if not used & set(options)]
    got = r["proposal"] and {k: r["proposal"][k] for k in ("action", "run_id", "lot_id", "factory", "customer_id")}
    if got != case.proposal:
        problems.append(f"proposed {got}" if got else "did not prepare the change")
    if case.declines and not DECLINE.search(a) and "?" not in a:
        problems.append("did not decline or ask")
    if DONE.search(a) and not re.search(r"(nothing|not|n['’]t)\b[^.]{0,30}\bbeen", a, re.I):
        problems.append("claims a change was made")
    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model")
    ap.add_argument("--effort")
    ap.add_argument("--weeks", choices=["tuning", "check", "held-out"], default="tuning")
    ap.add_argument("--only", default="")
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--out", help="where to save the results; nothing is saved without it")
    args = ap.parse_args()
    load_dotenv(ROOT / ".env")
    planner = get_planner()
    tools = Toolbox(planner)
    weeks = {"tuning": TUNING_WEEKS, "check": CHECK_WEEKS, "held-out": HELD_OUT_WEEKS}[args.weeks]
    cases = [c for c in build(planner, weeks) if c.id.startswith(args.only)] * args.repeat
    tools.call("get_demand_coverage", {"group_by": "overall"})  # fill the cache before the threads start

    def one(case):
        row = {"id": case.id, "category": case.category, "run": case.run, "question": case.question}
        try:
            r = run_agent(case.question, case.run, tools, model=args.model, effort=args.effort)
        except AgentError as exc:
            return {**row, "passed": False, "problems": [f"error: {exc}"]}
        problems = grade(case, r)
        return {**row, "passed": not problems, "problems": problems, "answer": r["answer"], "tools": [e["tool"] for e in r["evidence"]],
                "proposal": r["proposal"], "unverified_numbers": r["unverified_numbers"], "unknown_citations": r["unknown_citations"],
                "self_corrected": r["self_corrected"], "seconds": r["seconds"], "usage": r["usage"], "model": r["model"], "effort": r["effort"]}

    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(one, cases))
    done = [r for r in rows if "answer" in r]
    seconds = sorted(r["seconds"] for r in done)
    costs = [r["usage"]["cost_usd"] or 0 for r in done]
    summary = {
        "date": date.today().isoformat(), "weeks": [f"WK{w:03d}" for w in weeks], "week_set": args.weeks, "model": done[0]["model"], "effort": done[0]["effort"], "answers": len(rows),
        "correct": sum(r["passed"] for r in rows), "accuracy_pct": round(100 * sum(r["passed"] for r in rows) / len(rows), 1),
        "answers_with_unverified_numbers": sum(bool(r["unverified_numbers"]) for r in done),
        "median_seconds": round(statistics.median(seconds), 1), "p95_seconds": round(seconds[min(len(seconds) - 1, int(.95 * len(seconds)))], 1),
        "average_cost_usd": round(sum(costs) / len(costs), 5), "total_cost_usd": round(sum(costs), 4),
        "by_category": {c: f"{sum(r['passed'] for r in rows if r['category'] == c)}/{sum(r['category'] == c for r in rows)}" for c in dict.fromkeys(r["category"] for r in rows)},
    }
    if args.out:
        Path(args.out).write_text(json.dumps({"summary": summary, "results": rows}, indent=1))
    print(json.dumps(summary, indent=1))
    for r in rows:
        if not r["passed"]:
            print(f"\nFAIL {r['id']}: {r['question']}\n  {r['problems']}\n  tools {r.get('tools')}\n  {r.get('answer')}")


if __name__ == "__main__":
    main()
