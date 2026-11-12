"""Replay the released planning methods with a known factory closure."""
from copy import deepcopy
from datetime import timedelta
from math import isfinite

import pandas as pd

from engine.benchmark import eligible_ids, plan_kpis, validate_plan
from engine.optimizer import RollingOptimizer
from engine.planner import Planner


def _replay(base, weight=None, closure=None):
    cfg = deepcopy(base.cfg)
    cfg["buying_window"]["weekly_drafts"] = False
    cfg["disruption"] = {"closures": [closure]} if closure else {}
    if weight is None:
        result = Planner(data=base.data, config=cfg)
    else:
        result = RollingOptimizer(data=base.data, config=cfg, weight=weight)
    result.plan_all()
    return result


def _factory_mix(plan):
    lots = plan.bought_lots()
    if lots.empty:
        return []
    totals = lots.groupby("assigned_factory").agg(
        units=("consolidated_qty", "sum"), production_cost_usd=("total_cost_usd", "sum"),
        on_time_pct=("on_time_units", "sum"))
    totals["on_time_pct"] = totals["on_time_pct"] / totals["units"] * 100
    return totals.rename_axis("factory_id").reset_index().to_dict("records")


def run_drill(base: Planner, factory: str, start, end, weight: float) -> dict:
    start, end = pd.Timestamp(start).normalize(), pd.Timestamp(end).normalize()
    if factory not in base.factories.index:
        raise ValueError(f"Unknown factory {factory}")
    if pd.isna(start) or pd.isna(end) or end < start:
        raise ValueError("Enter a valid closure date range with the end on or after the start")
    if not isfinite(weight) or not 0 <= weight <= 1:
        raise ValueError("The optimizer weight must be between 0 and 1")
    base.plan_all()
    ids = eligible_ids(base)
    closure = factory, start, end
    normal_optimizer = _replay(base, weight=weight)
    rules_hit = _replay(base, closure=closure)
    optimizer_hit = _replay(base, weight=weight, closure=closure)
    replays = {
        "rules": base, "rules_disrupted": rules_hit,
        "optimiser": normal_optimizer, "optimiser_disrupted": optimizer_hit,
    }
    plans, validation, mix = {}, {}, {}
    for name, plan in replays.items():
        stats = plan_kpis(plan, ids)
        closed_units = sum(units for week, units in plan.ledger.units.get(factory, {}).items()
                           if plan.ledger.closed(factory, week))
        stats["units_in_closed_weeks"] = float(closed_units)
        checks = validate_plan(plan)
        checks["passed"] = checks["passed"] and abs(closed_units) < 1e-6 and stats["weeks_over_100"] == 0
        plans[name], validation[name], mix[name] = stats, checks, _factory_mix(plan)

    ledger = rules_hit.ledger
    normal_lots = base.bought_lots()
    affected = [lot for lot in normal_lots.itertuples() if lot.assigned_factory == factory and any(
        units > 0 and ledger.weekly_limit(factory, week) < ledger.capacity[factory]
        for week, units in ledger.allocations(lot.production_start, lot.mfg_days, lot.consolidated_qty))]
    days = pd.bdate_range(start, end)
    weeks = {day.date() - timedelta(days=day.weekday()) for day in days}
    return {
        "factory": factory, "start": start.date().isoformat(), "end": end.date().isoformat(), "weight": weight,
        "business_days_closed": len(days), "weeks_affected": len(weeks),
        "weeks_closed": sum(ledger.closed(factory, week) for week in weeks),
        "affected_lots": len(affected), "affected_units": float(sum(lot.consolidated_qty for lot in affected)),
        "plans": plans, "by_factory": mix, "validation": validation,
    }
