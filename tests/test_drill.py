from datetime import date

import pytest

from engine.capacity import CapacityLedger
from engine.drill import run_drill
from tests.test_client_clarifications import small_planner


def test_partial_closure_reduces_weekly_capacity_by_closed_weekdays():
    ledger = CapacityLedger({"F": 1000}, closures=[("F", "2026-01-14", "2026-01-17")])
    week = date(2026, 1, 12)
    assert ledger.weekly_limit("F", week) == 400
    assert ledger.weekly_limit("F", date(2026, 1, 19)) == 1000
    assert ledger.utilization_with("F", "2026-01-14", 3, 400) == 100
    assert ledger.utilization_with("F", "2026-01-14", 3, 401) > 100


@pytest.mark.parametrize("start,end,closed_days,closed_weeks", [
    ("2026-01-12", "2026-01-16", 5, 1),
    ("2026-01-14", "2026-01-16", 3, 0),
    ("2026-01-17", "2026-01-18", 0, 0),
])
def test_rolling_drill_replays_same_demand_with_reduced_capacity(start, end, closed_days, closed_weeks):
    base = small_planner(capacity=850)
    base.plan_all()
    original = base.bought_lots().copy()
    report = run_drill(base, "F", start, end, .25)

    assert report["business_days_closed"] == closed_days
    assert report["weeks_closed"] == closed_weeks
    assert report["weeks_affected"] == bool(closed_days)
    assert report["affected_units"] == (1200 if closed_days else 0)
    assert all(v["passed"] for v in report["validation"].values())
    for name, plan in report["plans"].items():
        assert plan["firm_units"] == 1200
        assert plan["units_bought"] + plan["units_not_bought"] == 1200
        assert plan["units_in_closed_weeks"] == 0
        assert plan["weeks_over_100"] == 0
        assert plan["units_bought"] == (0 if closed_days and name.endswith("_disrupted") else 1200)
    assert base.bought_lots().equals(original)
    assert not base.ledger.closures
