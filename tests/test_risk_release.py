import numpy as np
import pytest

from engine.risk import DelayModel, lot_risk, risk_report
from tests.conftest import needs_data, small_planner


def test_fractional_arrival_uses_the_end_of_the_requested_day():
    planner = small_planner()
    planner.plan_through("R2")
    model = DelayModel(planner)
    model.draws["F"] = np.array([-0.5, 0, 0.499, 0.5, 1])
    lots = planner.bought_lots().assign(mfg_days=7.5)
    row = lot_risk(planner, lots=lots, model=model).iloc[0]
    assert row.min_slack_days == 0
    assert row.p_on_time == pytest.approx(0.6)
    assert row.expected_on_time_units == pytest.approx(720)
    assert row.nsv_at_risk_usd == pytest.approx(40)


def test_risk_reports_purchases_even_when_the_run_has_not_been_planned():
    planner = small_planner()
    assert risk_report(planner, "R2")["units"] == 1200
    assert risk_report(planner, "R3")["lots"] == 0


def test_adjustable_delay_assumptions_keep_purchases_and_config_unchanged():
    planner = small_planner()
    planner.factories.loc["F", "mfg_lt_max_days"] = 17
    original = dict(planner.cfg["risk"])
    small = risk_report(planner, "R2", early_share=0.25, late_share=0.25)
    large = risk_report(planner, "R2", early_share=0.25, late_share=1)
    assert small["expected_on_time_pct"] > large["expected_on_time_pct"]
    assert small["planned_on_time_pct"] == large["planned_on_time_pct"]
    assert small["units"] == large["units"] == 1200
    assert planner.cfg["risk"] == original
    assert large["assumption"]["late_share_of_range"] == 1
    assert risk_report(planner, "R2", early_share=0.25, late_share=1) == large
    fixed = risk_report(planner, "R2", early_share=0, late_share=0)
    assert fixed["expected_on_time_pct"] == fixed["planned_on_time_pct"]


def test_risk_api_validates_and_uses_scenario_assumptions(monkeypatch):
    from fastapi.testclient import TestClient
    from api import main
    planner = small_planner()
    planner.factories.loc["F", "mfg_lt_max_days"] = 17
    monkeypatch.setattr(main, "automatic_planner", lambda: planner)
    monkeypatch.setattr(main, "planner", lambda: planner)
    main._risk.cache_clear()
    try:
        client = TestClient(main.app)
        small = client.get("/risk?run_id=R2&early_share=0.25&late_share=0.25")
        large = client.get("/risk?run_id=R2&early_share=0.25&late_share=1")
        assert small.status_code == large.status_code == 200
        assert small.json()["expected_on_time_pct"] > large.json()["expected_on_time_pct"]
        assert client.get("/risk?early_share=-1").status_code == 422
        assert client.get("/risk?late_share=3").status_code == 422
        assert client.get("/risk?late_share=nan").status_code == 422
    finally:
        main._risk.cache_clear()


@needs_data
def test_on_time_probability_rises_with_buffer(planner):
    model = DelayModel(planner)
    p = model.p_on_time("ACME-VN01", np.array([-30.0, 0.0, 3.0, 30.0]))
    assert p[0] == 0.0 and p[-1] == 1.0 and np.all(np.diff(p) >= 0)


@needs_data
def test_risk_report_is_consistent(planner):
    r = risk_report(planner)
    assert r["units"] == pytest.approx(planner.bought_lots()["consolidated_qty"].sum())
    assert 0 < r["expected_on_time_pct"] < 100
    assert sum(b["units"] for b in r["bands"]) == pytest.approx(r["units"])
