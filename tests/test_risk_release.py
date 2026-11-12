import numpy as np
import pytest

from engine.risk import DelayModel, lot_risk, risk_report
from tests.test_client_clarifications import small_planner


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
