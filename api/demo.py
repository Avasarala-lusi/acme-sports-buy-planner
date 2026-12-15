"""Public demo mode (DEMO_MODE=1): each visitor gets their own saved decisions, and AI questions are limited.

Everything here lives in memory or a temporary folder, so a restart clears it.
"""
import json
import os
import pickle
import re
import tempfile
import threading
import uuid
from collections import OrderedDict
from contextvars import ContextVar
from copy import deepcopy
from datetime import datetime, timezone
from functools import lru_cache
from http.cookies import CookieError, SimpleCookie
from pathlib import Path

from engine.config import ROOT, load_config
from engine.output import _config_hash
from engine.overrides import OverrideStore
from engine.planner import Planner

COOKIE = "demo_visitor"
FOLDER = Path(tempfile.gettempdir()) / "buy-planner-demo"
MAX_VISITOR_FILES = 500
MAX_VISITOR_PLANS = 8  # each changed plan is a separate replay held in memory
_visitor: ContextVar[str] = ContextVar("visitor", default="")
_lock = threading.Lock()
_plans: OrderedDict = OrderedDict()
_asked: dict = {"day": None, "total": 0, "visitors": {}}


def enabled() -> bool:
    return os.getenv("DEMO_MODE", "").strip() == "1"


class VisitorMiddleware:
    """Give every browser a random ID, so one visitor never sees another's changes."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not enabled():
            return await self.app(scope, receive, send)
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
        try:
            cookie = SimpleCookie(headers.get("cookie", "")).get(COOKIE)
        except CookieError:
            cookie = None
        visitor = cookie.value if cookie and re.fullmatch(r"[0-9a-f]{32}", cookie.value) else ""
        new = not visitor
        visitor = visitor or uuid.uuid4().hex

        async def send_with_cookie(message):
            if new and message["type"] == "http.response.start":
                secure = "; Secure" if headers.get("x-forwarded-proto") == "https" else ""
                value = f"{COOKIE}={visitor}; Path=/; Max-Age=86400; HttpOnly; SameSite=Lax{secure}"
                message = {**message, "headers": [*message["headers"], (b"set-cookie", value.encode())]}
            await send(message)

        token = _visitor.set(visitor)
        try:
            await self.app(scope, receive, send_with_cookie)
        finally:
            _visitor.reset(token)


def visitor_store() -> OverrideStore:
    return OverrideStore(FOLDER / f"{_visitor.get() or 'anonymous'}.json")


def has_changes() -> bool:
    return any(r.get("lots") or r.get("held_customers") or r.get("pulls") for r in visitor_store().data.values())


def build_checkpoints(automatic, until: str | None = None) -> dict:
    """Planner state just before each buying run, so a change only replays the weeks from that run on."""
    p = Planner(data=automatic.data, config=deepcopy(automatic.cfg))
    saved = {}
    for run_id in p.buying_runs():
        k = p.run_index[run_id]
        if until and k > p.run_index[until]:
            break
        if k:
            p.plan_through(p.runs["run_id"].iloc[k - 1])
        saved[run_id] = {"processed": p.processed, "open": dict(p.open), "outcomes": dict(p.outcomes),
                         "pr_notes": dict(p.pr_notes), "ledger": p.ledger.copy(), "lot_rows": len(p.lot_rows)}
    return saved


def checkpoint_file() -> Path:
    cfg = load_config()
    return ROOT / cfg["data"]["output_dir"] / f"demo_checkpoints_{_config_hash(cfg)}.pkl"


@lru_cache
def checkpoints() -> dict:
    path = checkpoint_file()
    return pickle.loads(path.read_bytes()) if path.exists() else {}  # our own file, written by scripts/prepare_demo.py


def resume(automatic, decisions: dict, saved: dict) -> Planner:
    """Replay saved decisions. Same result as a full replay, because a decision only affects its own run and later."""
    active = {run: deepcopy(r) for run, r in decisions.items() if r.get("lots") or r.get("held_customers") or r.get("pulls")}
    plan = Planner(data=automatic.data, config=deepcopy(automatic.cfg), decisions=active)
    plan.automatic_reference = automatic
    state = saved.get(min(active, key=automatic.run_index.get))
    if state:
        done = list(automatic.runs["run_id"].iloc[:state["processed"] + 1])
        plan.open, plan.outcomes, plan.pr_notes = dict(state["open"]), dict(state["outcomes"]), dict(state["pr_notes"])
        plan.ledger = state["ledger"].copy()
        plan.lot_rows = automatic.lot_rows[:state["lot_rows"]]
        plan.results = {r: automatic.results[r] for r in done}
        plan.snapshots = {r: automatic.snapshots[r] for r in done}
        plan.processed = state["processed"]
    return plan


def visitor_plan(automatic):
    """This visitor's plan. The last few are kept, so visitors do not push each other's plan out."""
    if not has_changes():
        return automatic
    store = visitor_store()
    key = json.dumps(store.data, sort_keys=True)
    with _lock:
        if key not in _plans:
            _plans[key] = resume(automatic, store.data, checkpoints())
            while len(_plans) > MAX_VISITOR_PLANS:
                _plans.popitem(last=False)
        _plans.move_to_end(key)
        return _plans[key]


def tidy_files():
    """Keep only the most recent visitors' saved decisions."""
    files = sorted(FOLDER.glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True) if FOLDER.exists() else []
    for old in files[MAX_VISITOR_FILES:]:
        old.unlink(missing_ok=True)


def question_limit_message() -> str | None:
    """Count one AI question. Returns a message instead when today's limit is reached."""
    total = int(os.getenv("DEMO_DAILY_QUESTIONS", "200"))
    each = int(os.getenv("DEMO_VISITOR_QUESTIONS", "20"))
    today = datetime.now(timezone.utc).date()
    with _lock:
        if _asked["day"] != today:
            _asked.update(day=today, total=0, visitors={})
        mine = _asked["visitors"].get(_visitor.get(), 0)
        if _asked["total"] >= total:
            return "The demo has reached its AI question limit for today. Everything else still works."
        if mine >= each:
            return f"You have used your {each} AI questions for today. Everything else still works."
        _asked["total"] += 1
        _asked["visitors"][_visitor.get()] = mine + 1
    return None
