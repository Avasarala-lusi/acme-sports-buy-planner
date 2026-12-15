"""Read-only planning tools for the agent.

Every number the agent can report is calculated here by the planning engine, not by the model.
No tool saves anything: propose_change only describes a change that a person may approve.
"""
from functools import lru_cache
from math import isfinite

import pandas as pd

from engine import forecast, risk
from engine.calendar import window_label
from engine.impact import impact_report
from engine.overrides import ensure_decidable
from engine.rules.timing import delivery_date
from engine.planner import FUTURE_FORECAST, PLANNER_REVIEW, UNRESOLVED_MOQ, UNRESOLVED_MPQ
from sim import scenarios

MAX_ROWS = 10
CHANGES = ["approve_lot", "cancel_lot", "delay_lot", "switch_factory", "hold_customer"]
GROUPS = {"market": "by_market", "category": "by_category", "product_line": "by_product_line",
          "factory": "by_factory", "channel": "by_channel", "customer": "top_customers"}


class ToolError(ValueError):
    """A problem the model can fix or must explain, such as an unknown lot."""


@lru_cache(maxsize=2)
def _coverage(planner):
    return impact_report(planner, 21.0)


def _clean(value):
    """JSON-safe values, with dates as YYYY-MM-DD and no float noise."""
    if isinstance(value, dict):
        return {str(k): _clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value]
    if hasattr(value, "item"):
        value = value.item()
    if value is None or value is pd.NaT:
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()[:10]
    if isinstance(value, float):
        if not isfinite(value):
            return None
        value = round(value, 2)
        return int(value) if value.is_integer() else value
    return value


class Toolbox:
    """Tools bound to one plan. `planner` includes saved decisions; `automatic` is the untouched plan."""

    def __init__(self, planner, automatic=None):
        self.p = planner
        self.automatic = automatic or planner
        self.factories = list(planner.factories.index)
        self.markets = sorted(planner.prs["market_destination"].unique())

    # ---------------------------------------------------------------- lookups shared by the tools
    def _run(self, run_id):
        if run_id not in self.p.run_index:
            raise ToolError(f"Unknown run {run_id}. Runs go from {self.p.runs['run_id'].iloc[0]} to {self.p.runs['run_id'].iloc[-1]}.")
        return self.p.run_result(run_id)

    def _lots(self, run_id):
        lots = self._run(run_id).lots.copy()
        if len(lots) and "decision" not in lots:
            lots["decision"] = lots["auto_decision"]
        return lots

    def _bought(self, run_id):
        lots = self._lots(run_id)
        return lots[(lots["decision"] == "Buy") & (lots["consolidated_qty"] > 0)] if len(lots) else lots

    def _lot(self, run_id, lot_id):
        lots = self._lots(run_id)
        match = lots[(lots["lot_id"] == lot_id) | (lots["lot_id"].str.split("-").str[-1] == lot_id)] if len(lots) else lots
        if len(match) != 1:
            raise ToolError(f"Lot {lot_id} is not in {run_id}. Use find_lots to get exact lot IDs.")
        return match.iloc[0]

    def _factory(self, factory):
        if factory not in self.factories:
            raise ToolError(f"Unknown factory {factory}. Factories: {', '.join(self.factories)}.")
        return factory

    def _customer_rows(self, run_id):
        lots = self._bought(run_id)
        if not len(lots):
            return pd.DataFrame(columns=["customer_id", "name", "segment", "units", "sales_value_usd"])
        prs = self.p.prs.loc[lots["pr_ids"].str.split(",").explode().loc[lambda s: s.ne("")]]
        rows = prs.groupby("customer_id").agg(units=("requested_qty", "sum"), sales_value_usd=("nsv", "sum")).reset_index()
        info = self.p.data.customers.set_index("customer_id")
        for col in ("name", "segment"):
            rows[col] = rows["customer_id"].map(info[col]) if col in info else None
            rows[col] = rows[col].where(rows[col].notna(), None)
        return rows.sort_values("sales_value_usd", ascending=False)

    def _find_customer(self, run_id, text):
        rows = self._customer_rows(run_id)
        term = str(text or "").strip().lower()
        exact = rows[(rows["customer_id"].str.lower() == term) | (rows["name"].fillna("").str.lower() == term)]
        hits = exact if len(exact) else rows[rows.apply(lambda r: term in f"{r['customer_id']} {r['name'] or ''}".lower(), axis=1)] if term and len(rows) else rows.iloc[0:0]
        if len(hits) == 1:
            return hits.iloc[0]["customer_id"]
        if len(hits) > 1:
            raise ToolError("Several customers match; ask which one: " + ", ".join(hits["customer_id"].head(8)))
        raise ToolError(f"No customer matching '{text}' has purchases in {run_id}.")

    def _summary(self, run_id):
        r, lots = self._run(run_id), self._lots(run_id)
        buy = self._bought(run_id)
        review = lots[lots["decision"] == "Review"] if len(lots) else lots
        total = lambda df, col: float(df[col].sum()) if len(df) else 0.0
        units, on_time = total(buy, "consolidated_qty"), total(buy, "on_time_units")
        out = r.outcomes
        qty = lambda kinds: float(self.p.prs.loc[out.loc[out["outcome"].isin(kinds), "pr_id"], "requested_qty"].sum()) if len(out) else 0.0
        run = self.p.runs.set_index("run_id").loc[run_id]
        return {
            "run_id": run_id, "run_date": run["mrp_freeze_datetime_utc"], "season": run["season"],
            "status": "buying run" if r.is_buying_run else "draft", "buying_window": window_label(r.buy_date), "purchase_date": r.buy_date,
            "lots_bought": len(buy), "units_bought": units, "production_cost_usd": total(buy, "total_cost_usd"),
            "cost_per_unit_usd": total(buy, "total_cost_usd") / units if units else 0.0,
            "units_on_time": on_time, "units_late": units - on_time, "units_on_time_pct": on_time / units * 100 if units else 0.0,
            "late_lots": int((~buy["on_time"].astype(bool)).sum()) if len(buy) else 0,
            "lots_at_backup_factory": int(buy["backup_routed"].astype(bool).sum()) if len(buy) else 0,
            "lots_needing_review": len(review), "units_needing_review": qty([PLANNER_REVIEW]),
            "units_unresolved": qty([UNRESOLVED_MOQ, UNRESOLVED_MPQ]), "units_moved_to_future": qty([FUTURE_FORECAST]),
        }

    # ---------------------------------------------------------------- tools
    def get_plan_summary(self, run_id):
        buy = self._bought(run_id)
        by = [] if not len(buy) else [
            {"factory": f, "lots": len(g), "units": g["consolidated_qty"].sum(), "cost_usd": g["total_cost_usd"].sum(),
             "units_on_time_pct": g["on_time_units"].sum() / g["consolidated_qty"].sum() * 100}
            for f, g in buy.groupby("assigned_factory")]
        return {**self._summary(run_id), "by_factory": sorted(by, key=lambda x: -x["units"])}

    def compare_runs(self, run_id, other_run_id):
        a, b = self._summary(run_id), self._summary(other_run_id)
        change = {k: b[k] - a[k] for k in a if isinstance(a[k], (int, float)) and not isinstance(a[k], bool)}
        return {"first": a, "second": b, "change_from_first_to_second": change}

    def find_lots(self, run_id, decision, factory, market, article_id, category, only_late, only_backup, sort_by, limit):
        lots = self._lots(run_id)
        if not len(lots):
            return {"run_id": run_id, "matching_lots": 0, "matching_units": 0, "lots": []}
        for col, value in [("decision", decision), ("assigned_factory", factory), ("market_destination", market),
                           ("article_id", article_id), ("category", category)]:
            if value:
                lots = lots[lots[col] == value]
        if only_late:
            lots = lots[~lots["on_time"].astype(bool)]
        if only_backup:
            lots = lots[lots["backup_routed"].astype(bool)]
        key = {"units": "consolidated_qty", "cost": "total_cost_usd", "days_late": "inventory_exposure_days"}[sort_by or "units"]
        top = lots.sort_values([key, "lot_id"], ascending=[False, True]).head(min(limit or 5, MAX_ROWS))
        return {"run_id": run_id, "matching_lots": len(lots), "matching_units": lots["consolidated_qty"].sum(),
                "matching_cost_usd": lots["total_cost_usd"].sum(),
                "lots": [{"lot_id": x.lot_id, "article_id": x.article_id, "category": x.category, "market": x.market_destination,
                          "decision": x.decision, "units": x.consolidated_qty, "cost_usd": x.total_cost_usd,
                          "factory": x.assigned_factory, "primary_factory": x.primary_factory,
                          "required_date": x.earliest_rdd, "arrival_date": x.suggested_rdd,
                          "days_late": max(0, x.inventory_exposure_days)} for x in top.itertuples()]}

    def explain_lot(self, run_id, lot_id):
        x = self._lot(run_id, lot_id)
        ledger = self.p.snapshots[run_id]
        prs = self.p.prs.loc[[i for i in x["pr_ids"].split(",") if i]]
        return {
            "lot_id": x["lot_id"], "article_id": x["article_id"], "category": x["category"], "market": x["market_destination"],
            "decision": x["decision"], "units": x["consolidated_qty"], "purchase_requests": len(prs),
            "cost_usd": x["total_cost_usd"], "cost_vs_primary_factory_usd": x["cost_delta_vs_primary_usd"],
            "sales_value_usd": x["nsv_usd"], "factory_making_this_lot": x["assigned_factory"],
            "usual_factory": x["primary_factory"], "moved_to_backup": bool(x["backup_routed"]),
            "certified_factories": sorted(self.p.certified[x["article_id"]]),
            "required_date": x["earliest_rdd"], "arrival_date": x["suggested_rdd"], "days_late": max(0, x["inventory_exposure_days"]),
            "units_on_time": x["on_time_units"],
            "factory_load_when_assigned_pct": x["util_after_pct"],
            "factory_peak_load_in_final_plan_pct": ledger.utilization(x["assigned_factory"], ledger.weeks_for(x["production_start"], x["mfg_days"])),
            "reasons": [s.strip() for s in str(x["reason"]).split(" | ") if s.strip()],
            "warnings": [s.strip() for s in str(x["warnings"]).split(" | ") if s.strip()],
            "customers": sorted(prs["customer_id"].dropna().unique())[:MAX_ROWS],
        }

    def get_factory_load(self, run_id, factory):
        self._run(run_id)
        table = self.p.snapshots[run_id].table()
        start = pd.Timestamp(self.p.runs.set_index("run_id").loc[run_id, "mrp_freeze_datetime_utc"]).normalize() - pd.Timedelta(days=6)
        table = table[pd.to_datetime(table["week"]) >= start]
        names = [self._factory(factory)] if factory else self.factories
        out = []
        for f in names:
            t = table[table["factory_id"] == f].sort_values("week")
            peak = t.loc[t["utilization_pct"].idxmax()] if len(t) else None
            row = {"factory": f, "country": self.p.factories.loc[f, "country"], "weekly_capacity_units": self.p.factories.loc[f, "weekly_capacity_units"],
                   "peak_load_pct": peak["utilization_pct"] if peak is not None else 0, "peak_week": peak["week"] if peak is not None else None,
                   "weeks_at_or_above_85_pct": int((t["utilization_pct"] >= 85).sum()) if len(t) else 0}
            if factory:
                row["weeks"] = [{"week": w.week, "units_in_production_that_week": w.units, "load_pct": w.utilization_pct} for w in t.head(16).itertuples()]
            out.append(row)
        return {"run_id": run_id, "note": "Load from purchases committed up to this run, from this run's week onward", "factories": out}

    def get_customers(self, run_id, search, limit):
        self._run(run_id)
        rows = self._customer_rows(run_id)
        if search:
            rows = rows[rows.apply(lambda r: search.lower() in f"{r['customer_id']} {r['name'] or ''}".lower(), axis=1)] if len(rows) else rows
        return {"run_id": run_id, "matching_customers": len(rows), "customers": rows.head(min(limit or 5, MAX_ROWS)).to_dict("records")}

    def simulate_production_delay(self, run_id, factory, days):
        self._run(run_id)
        if not 1 <= days <= 60:
            raise ToolError("Delay must be 1 to 60 days.")
        r = scenarios.delay_factory(self.p, run_id, self._factory(factory), days)
        lots = r["lots"]
        before = int((lots["arrival_before"] > lots["rdd"]).sum()) if len(lots) else 0
        return {"run_id": run_id, "factory": factory, "days": days, "lots_affected": len(lots),
                "units_affected": lots["qty"].sum() if len(lots) else 0,
                "late_lots_before": before, "late_lots_after": r["lots_late"], "newly_late_lots": r["lots_late"] - before,
                "late_units_after": lots["late_units"].sum() if len(lots) else 0,
                "sales_value_at_risk_usd": r["nsv_at_risk_usd"], "customers_affected": len(r["customers"]),
                "top_customers": r["customers"].head(5).to_dict("records"), "note": "Simulation only; nothing was changed"}

    def simulate_customer_hold(self, run_id, customer):
        customer_id = self._find_customer(run_id, customer)
        r = scenarios.hold_customer(self.p, run_id, customer_id)
        lots = r["lots"]
        bought = set(self._bought(run_id)["lot_id"])
        lots = lots[lots["lot_id"].isin(bought)] if len(lots) else lots
        return {"run_id": run_id, "customer_id": customer_id, "lots_affected": len(lots),
                "units_removed": lots["qty_removed"].sum() if len(lots) else 0,
                "sales_value_at_risk_usd": lots["nsv_at_risk_usd"].sum() if len(lots) else 0,
                "lots_below_minimum_order": int((~lots["moq_ok"].astype(bool)).sum()) if len(lots) else 0,
                "note": "Simulation only; nothing was changed"}

    def simulate_factory_switch(self, run_id, lot_id, factory):
        lot = self._lot(run_id, lot_id)
        if lot["assigned_factory"] == self._factory(factory):
            raise ToolError(f"{lot['lot_id']} is already at {factory}.")
        r = scenarios.swap_factory(self.p, run_id, lot["lot_id"], factory)
        keep = ["valid", "message", "lot_id", "from_factory", "to_factory", "cost_before_usd", "cost_after_usd", "cost_delta_usd",
                "arrival_before", "arrival_after", "on_time_after", "target_load_before_pct", "over_capacity", "moq_still_met",
                "mpq_source_ok", "mpq_target_ok"]
        out = {k: r[k] for k in keep if k in r}
        if r["valid"]:
            out["target_load_after_pct"] = r["target_utilization_pct"]
            out["required_date"] = lot["earliest_rdd"]
        return {**out, "note": "Simulation only; nothing was changed"}

    def simulate_factory_closure(self, run_id, factory):
        """Close a factory to this run's purchases and see which lots fit at another certified factory."""
        self._factory(factory)
        self._run(run_id)
        lots = self._bought(run_id)
        lots = lots[lots["assigned_factory"] == factory] if len(lots) else lots
        ledger = self.p.snapshots[run_id].copy()
        hard = self.p.cfg["capacity"]["hard_limit_pct"]
        buy_date = self.p.run_result(run_id).buy_date
        moved, stuck, to, delta, late = [], [], {}, 0.0, 0
        for x in lots.sort_values(["nsv_usd", "lot_id"], ascending=[False, True]).itertuples():
            ids, options = x.pr_ids.split(","), []
            for f in sorted(set(self.p.certified[x.article_id]) - {factory}):
                m, t = self.p.lot_lead_times(ids, f)
                load = ledger.utilization_with(f, buy_date, m, x.consolidated_qty)
                if load <= hard + 1e-9:
                    options.append((load, f, m, t))
            if not options:
                stuck.append(x)
                continue
            load, f, m, t = min(options)
            ledger.add(f, buy_date, m, x.consolidated_qty)
            moved.append(x)
            to[f] = to.get(f, 0) + x.consolidated_qty
            delta += x.consolidated_qty * x.unit_cost_usd * float(self.p.factories.loc[f, "cost_multiplier"]) - x.total_cost_usd
            late += delivery_date(buy_date, m, t) > x.earliest_rdd
        units = lambda rows: sum(r.consolidated_qty for r in rows)
        return {"run_id": run_id, "closed_factory": factory, "lots_affected": len(lots), "units_affected": units(moved) + units(stuck),
                "lots_that_fit_elsewhere": len(moved), "units_that_fit_elsewhere": units(moved), "units_by_new_factory": to,
                "lots_with_no_room": len(stuck), "units_with_no_room": units(stuck), "sales_value_with_no_room_usd": sum(r.nsv_usd for r in stuck),
                "cost_change_for_moved_lots_usd": delta, "late_lots_after_move": int(late),
                "note": "Quick estimate for this run's purchases only, placed by sales value at the least-loaded certified factory. "
                        "Minimum order checks are not repeated. The Disruption drill replays the full history. Nothing was changed."}

    def get_demand_coverage(self, group_by):
        r = _coverage(self.automatic)
        out = {"scope": "Automatic plan, all 100 runs, firm demand only", "firm_units": r["firm_units"],
               "overall": {k: {"units": v["units"], "share_pct": v["share_pct"]} for k, v in r["plan"].items()}}
        if group_by and group_by != "overall":
            rows = r[GROUPS[group_by]]
            out["groups"] = [{"name": next(iter(x.values())), "units": x["units"], "on_time_pct": x["plan_on_time_pct"],
                              "late_units": x["plan_late_units"], "not_bought_units": x["not_bought_units"]} for x in rows[:MAX_ROWS]]
        return out

    def get_load_forecast(self, run_id, factory):
        self._run(run_id)
        _, windows = forecast.forecast_load(self.p, run_id)
        if factory:
            windows = windows[windows["factory_id"] == self._factory(factory)]
        return {"run_id": run_id, "note": "Advisory forecast; known demand plus demand that has not arrived yet",
                "early_warnings": int(windows["early_warning"].sum()),
                "windows": windows[["window", "factory_id", "known_peak_pct", "forecast_peak_pct", "early_warning"]].to_dict("records")}

    def get_delivery_risk(self, run_id):
        self._run(run_id)
        r = risk.risk_report(self.automatic, run_id)
        return {"run_id": run_id, "planned_on_time_pct": r["planned_on_time_pct"], "simulated_on_time_pct": r["expected_on_time_pct"],
                "sales_value_at_risk_usd": r["nsv_at_risk_usd"], "planned_on_time_but_at_risk_lots": r["planned_on_time_but_at_risk_lots"],
                "by_factory": [{"factory": x["assigned_factory"], "planned_on_time_pct": x["planned_on_time_pct"],
                                "simulated_on_time_pct": x["expected_on_time_pct"]} for x in r["by_factory"]],
                "basis": "Shares are of units, not lots", "note": "20,000 simulated lead times per factory, based on assumed variation"}

    def propose_change(self, action, run_id, lot_id, factory, customer):
        """Describe a change for a person to approve. This never saves anything."""
        self._run(run_id)
        try:
            ensure_decidable(self.p, run_id)
        except ValueError as exc:
            raise ToolError(str(exc)) from None
        warnings = []
        proposal = {"action": action, "run_id": run_id, "lot_id": None, "factory": None, "customer_id": None}
        if action == "hold_customer":
            proposal["customer_id"] = self._find_customer(run_id, customer)
            text = f"Hold {proposal['customer_id']} in {run_id}"
        else:
            if not lot_id:
                raise ToolError("This change needs an exact lot ID.")
            lot = self._lot(run_id, lot_id)
            proposal["lot_id"] = lot["lot_id"]
            text = {"approve_lot": "Approve", "cancel_lot": "Cancel", "delay_lot": "Delay by one buying window", "switch_factory": "Move"}[action] + f" {lot['lot_id']}"
            if action == "switch_factory":
                if not factory:
                    raise ToolError("Switching needs a target factory.")
                if self._factory(factory) == lot["assigned_factory"]:
                    raise ToolError(f"{lot['lot_id']} is already at {factory}.")
                if factory not in self.p.certified[lot["article_id"]]:
                    raise ToolError(f"{factory} is not certified for {lot['article_id']}. Certified: {', '.join(sorted(self.p.certified[lot['article_id']]))}.")
                proposal["factory"] = factory
                move = scenarios.swap_factory(self.p, run_id, lot["lot_id"], factory)
                if move["over_capacity"]:
                    warnings.append(f"{factory} would reach {move['target_utilization_pct']}% of capacity, so the engine would send the lot to review instead of buying it")
                if not move["mpq_target_ok"]:
                    warnings.append(f"{factory} would be below its minimum production quantity for this article")
                text += f" from {lot['assigned_factory']} to {factory}"
        return {"proposal": {**proposal, "summary": text, "warnings": warnings}, "status": "Waiting for the planner's approval. Nothing has been changed."}

    # ---------------------------------------------------------------- calling
    def call(self, name, arguments):
        """Run one tool. Problems come back as data so the model can correct itself or explain."""
        if name not in {s["name"] for s in self.schemas()}:
            return {"error": f"Unknown tool {name}"}
        try:
            return _clean(getattr(self, name)(**arguments))
        except ToolError as exc:
            return {"error": str(exc)}
        except TypeError:
            return {"error": f"Wrong arguments for {name}"}

    def schemas(self):
        run = {"type": "string", "description": "Run ID such as MRP-WK019"}
        opt = lambda values, text="": {"type": ["string", "null"], "enum": [*values, None], "description": text}
        factory, maybe_factory = {"type": "string", "enum": self.factories}, opt(self.factories, "Factory, or null for all")
        text = lambda d: {"type": "string", "description": d}
        maybe = lambda kind, d="": {"type": [kind, "null"], "description": d}
        limit = maybe("integer", f"Rows to return, up to {MAX_ROWS}; null for 5")
        lot = text("Exact lot ID, such as MRP-WK019-Le26a43fe95cd")
        spec = [
            ("get_plan_summary", "Totals for what one run buys: lots, units, cost, on-time share, backup use, review queue, and the same split by factory.", {"run_id": run}),
            ("compare_runs", "Both runs' totals and the differences, already calculated.", {"run_id": run, "other_run_id": run}),
            ("find_lots", "Filter and rank the lots in a run. Returns totals for all matches and the top rows. Set decision to Buy for what is being purchased, spent, or shipped; "
              "null mixes in lots that are only waiting for review. Use null for other filters you do not need.",
             {"run_id": run, "decision": opt(["Buy", "Review", "No-Go", "Delay"], "Buy = being purchased; Review = waiting for a planner"), "factory": maybe_factory,
              "market": opt(self.markets, "Two-letter market"), "article_id": maybe("string"), "category": opt(["footwear", "apparel"]),
              "only_late": {"type": "boolean"}, "only_backup": {"type": "boolean", "description": "Only lots moved away from their primary factory"},
              "sort_by": {"type": "string", "enum": ["units", "cost", "days_late"]}, "limit": limit}),
            ("explain_lot", "Why one lot was bought, moved, or sent to review: every rule that applied, factory loads, dates, and warnings.", {"run_id": run, "lot_id": lot}),
            ("get_factory_load", "How full factories are, by production week, from all purchases so far. Name one factory to also get its week-by-week load. "
              "For how many units a run buys from a factory, use get_plan_summary.", {"run_id": run, "factory": maybe_factory}),
            ("get_customers", "Customers with purchases in a run, ranked by sales value.", {"run_id": run, "search": maybe("string", "Part of a name or ID, or null"), "limit": limit}),
            ("simulate_production_delay", "What happens if one factory runs late by a number of days (1-60).", {"run_id": run, "factory": factory, "days": {"type": "integer"}}),
            ("simulate_customer_hold", "What happens if a customer's orders are held this window.", {"run_id": run, "customer": text("Customer ID or name")}),
            ("simulate_factory_switch", "What happens if one lot moves to another factory.", {"run_id": run, "lot_id": lot, "factory": factory}),
            ("simulate_factory_closure", "What happens to a run's purchases if a factory closes: how much fits elsewhere and how much has no room.", {"run_id": run, "factory": factory}),
            ("get_demand_coverage", "On-time, late, and unbought demand over all 100 runs.", {"group_by": {"type": "string", "enum": ["overall", *GROUPS]}}),
            ("get_load_forecast", "Expected factory load over the next four buying windows, including demand that has not arrived.", {"run_id": run, "factory": maybe_factory}),
            ("get_delivery_risk", "Simulated on-time share for a run when lead times vary.", {"run_id": run}),
            ("propose_change", "Prepare a change for the planner to approve. Use only when the user asks for a change. It saves nothing.",
             {"action": {"type": "string", "enum": CHANGES}, "run_id": run, "lot_id": maybe("string", "Exact lot ID, for lot changes"),
              "factory": opt(self.factories, "Target factory, for switch_factory"), "customer": maybe("string", "Customer ID or name, for hold_customer")}),
        ]
        return [{"type": "function", "name": name, "description": about, "strict": True,
                 "parameters": {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}}
                for name, about, props in spec]
