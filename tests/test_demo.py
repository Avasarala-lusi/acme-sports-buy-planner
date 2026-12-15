"""Public demo mode: visitors are kept apart and AI questions are limited."""
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api import demo, main
from engine.overrides import OverrideStore
from tests.conftest import needs_data

RUN = "MRP-WK004"
pytestmark = needs_data


@pytest.fixture
def visitor(planner, monkeypatch, tmp_path):
    monkeypatch.setenv("DEMO_MODE", "1")
    monkeypatch.setattr(demo, "FOLDER", tmp_path)
    monkeypatch.setattr(main, "_automatic_planner", lambda: planner)
    demo._plans.clear()
    demo._asked.update(day=None, total=0, visitors={})
    yield lambda: TestClient(main.app)
    demo._plans.clear()


def test_changes_stay_with_the_visitor_who_made_them(visitor, planner):
    a, b = visitor(), visitor()
    before = b.get(f"/plan/{RUN}").json()
    lots = planner.run_result(RUN).lots
    lot = lots[lots["auto_decision"] == "Buy"]["lot_id"].iloc[0]
    assert a.put(f"/overrides/{RUN}/lots/{lot}", json={"decision": "No-Go", "factory": None, "note": ""}).status_code == 200
    assert a.get(f"/plan/{RUN}").json()["manual_changes"] == 1
    assert b.get(f"/plan/{RUN}").json() == before
    assert lot not in b.get(f"/overrides/{RUN}").json()["lots"]
    assert a.get("/checks").status_code == a.get("/export-all").status_code == 409
    a.delete(f"/overrides/{RUN}")
    assert a.get(f"/plan/{RUN}").json() == before


def test_resuming_gives_the_same_plan_as_a_full_replay(planner, tmp_path):
    saved = demo.build_checkpoints(planner, "MRP-WK011")
    store = OverrideStore(tmp_path / "o.json")
    lots = planner.run_result("MRP-WK008").lots
    buy = lots[lots["auto_decision"] == "Buy"]["lot_id"]
    store.set_lot(planner, "MRP-WK008", buy.iloc[0], "No-Go")
    store.set_lot(planner, "MRP-WK008", buy.iloc[1], "Delay")
    store.hold_customer("MRP-WK011", "KEY-AMAZON")
    fast, full = demo.resume(planner, store.data, saved), demo.resume(planner, store.data, {})
    assert fast.processed == planner.run_index["MRP-WK008"] - 1 and full.processed == -1
    for p in (fast, full):
        p.plan_through("MRP-WK017")
    for run in planner.runs["run_id"].iloc[:planner.run_index["MRP-WK017"] + 1]:
        pd.testing.assert_frame_equal(fast.run_result(run).lots, full.run_result(run).lots)
        pd.testing.assert_frame_equal(fast.run_result(run).outcomes, full.run_result(run).outcomes)
        assert fast.snapshots[run].units == full.snapshots[run].units
    assert (fast.open, fast.outcomes, fast.lot_rows) == (full.open, full.outcomes, full.lot_rows)


def test_a_forged_visitor_id_is_replaced(visitor, tmp_path):
    r = visitor().get(f"/overrides/{RUN}", headers={"cookie": "demo_visitor=../../etc/passwd"})
    assert r.status_code == 200 and "demo_visitor=" in r.headers["set-cookie"] and "HttpOnly" in r.headers["set-cookie"]


def test_ai_questions_are_limited_per_visitor_and_per_day(visitor, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("DEMO_VISITOR_QUESTIONS", "2")
    monkeypatch.setenv("DEMO_DAILY_QUESTIONS", "3")
    ask = lambda c: c.post("/agent/ask", json={"run_id": RUN, "question": "hi"})
    a, b = visitor(), visitor()
    a.get("/runs"), b.get("/runs")
    assert [ask(a).status_code for _ in range(3)] == [503, 503, 429]
    assert [ask(b).status_code for _ in range(2)] == [503, 429]
    assert "for today" in ask(b).json()["detail"]


def test_slow_drill_is_off_in_the_demo(visitor):
    c = visitor()
    assert c.get("/features").json()["drill"] is False and c.get("/features").json()["demo"] is True
    assert c.post("/drill", json={"factory": "ACME-VN01", "start": "2026-01-05", "end": "2026-01-09"}).status_code == 409


def test_normal_mode_has_no_visitor_cookie(monkeypatch, planner):
    monkeypatch.delenv("DEMO_MODE", raising=False)
    monkeypatch.setattr(main, "_automatic_planner", lambda: planner)
    r = TestClient(main.app).get("/features")
    assert "set-cookie" not in r.headers and r.json()["demo"] is False
