"""Priority-preserving joint factory assignment, one received-demand window at a time.

Cost/service and benchmark views use RollingOptimizer and solve(). The shared
Planner cascade owns eligibility, MOQ, grouping, piggyback and final MPQ checks.
Each window preserves previous capacity commitments, fixes purchase admission in
priority order, then trades production cost against planned on-time units.
"""
from __future__ import annotations

import time

import numpy as np
import pandas as pd
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix

from engine.capacity import CapacityLedger
from engine.planner import Planner
from engine.risk import DelayModel
from engine.rules.quantities import mpq_for


def universe(planner: Planner) -> pd.DataFrame:
    """Lots to plan: the rule plan's bought lots, plus review lots with each requisition kept once (first window)
    and never one that the rules bought later."""
    lots = planner.all_lots()
    # Newly exposed backlog rows are planner exceptions, not automatic optimizer
    # candidates (they may be below MOQ or conflict with forecast exclusion).
    if "review_only" in lots:
        lots = lots[~lots["review_only"].fillna(False)]
    decision = lots["auto_decision"]
    bought = lots[decision == "Buy"].copy()
    bought["rule_factory"] = bought["assigned_factory"]
    seen = {p for ids in bought["pr_ids"] for p in ids.split(",")}
    rows = []
    review = lots[decision == "Review"].copy()
    review["k"] = review["run_id"].map(planner.run_index)
    for r in review.sort_values(["k", "earliest_rdd"]).itertuples():
        ids = [p for p in r.pr_ids.split(",") if p not in seen]
        if not ids:
            continue
        seen.update(ids)
        rows.append({"lot_id": r.lot_id, "run_id": r.run_id, "article_id": r.article_id, "category": r.category,
                     "market_destination": r.market_destination, "primary_factory": r.primary_factory,
                     "pr_ids": ",".join(ids), "last_chance": r.last_chance, "rule_factory": None})
    cols = ["lot_id", "run_id", "article_id", "category", "market_destination", "primary_factory", "pr_ids",
            "last_chance", "rule_factory"]
    u = pd.concat([bought[cols], pd.DataFrame(rows, columns=cols)], ignore_index=True)
    u["qty"] = u["pr_ids"].map(lambda s: sum(planner.rows[p]["requested_qty"] for p in s.split(","))).astype(float)
    u["start"] = u["run_id"].map(lambda r: pd.Timestamp(planner.results[r].buy_date))
    u["season"] = u["run_id"].map(planner.runs.set_index("run_id")["season"])
    return u


def options(planner: Planner, u: pd.DataFrame, model: DelayModel | None = None) -> pd.DataFrame:
    """Every certified factory for every lot: lead times, arrival, cost, late and expected on-time units, and the
    lot's units per production week."""
    ledger = CapacityLedger(planner.factories["weekly_capacity_units"].to_dict(),
                            planner.cfg["capacity"]["spread_over_manufacturing"])
    mult = planner.factories["cost_multiplier"].astype(float).to_dict()
    rows = []
    for i, lot in enumerate(u.itertuples()):
        ids = lot.pr_ids.split(",")
        qty = np.array([planner.rows[p]["requested_qty"] for p in ids], dtype=float)
        rdd = pd.to_datetime([planner.rows[p]["rdd_original"] for p in ids])
        unit_cost = float(planner.rows[ids[0]]["unit_cost_usd"])
        for f in sorted(planner.certified[lot.article_id]):
            m, t = planner.lot_lead_times(ids, f)
            arrival = (lot.start + pd.Timedelta(days=float(m) + float(t))).normalize()
            slack = np.asarray((rdd - arrival).days, dtype=float)
            p = model.p_on_time(f, slack) if model is not None else (slack >= 0).astype(float)
            rows.append({"lot": i, "factory": f, "mfg": float(m), "trans": float(t), "arrival": arrival,
                         "cost": lot.qty * unit_cost * mult[f], "on_time_units": float(qty[slack >= 0].sum()),
                         "expected_on_time_units": float((qty * p).sum()),
                         "alloc": ledger.allocations(lot.start, m, lot.qty)})
    return pd.DataFrame(rows)


def solve(planner: Planner, weight: float, u: pd.DataFrame | None = None, opts: pd.DataFrame | None = None,
          closures=None, enforce_mpq: bool | None = None, time_limit: float | None = None,
          committed: CapacityLedger | None = None, allow_topup: bool = False) -> dict:
    """One known buying window. Fix admissions in priority order, then optimize factories.

    Lexicographic binary blocks avoid huge priority coefficients and do not let a
    large low-priority order displace a feasible high-priority one. No delay model
    is used: service means units arriving by their original requested dates.
    """
    if enforce_mpq is False:
        raise ValueError('MPQ cannot be disabled for an optimizer plan')
    cfg = planner.cfg.get('optimizer', {})
    limit = float(time_limit or cfg.get('time_limit_s', 20))
    u = universe(planner) if u is None else u.copy().reset_index(drop=True)
    if len(u) and u['run_id'].nunique() != 1:
        raise ValueError('Solve one buying window at a time; use RollingOptimizer for historical replay')
    if not len(u):
        return dict(weight=float(weight), choice=pd.Series(dtype=int), status='No candidates', gap_pct=0.,
                    objective=0., seconds=0., u=u, opts=pd.DataFrame(), priority_proven=True)
    opts = options(planner, u) if opts is None else opts.copy().reset_index(drop=True)
    ledger = committed or CapacityLedger(planner.factories['weekly_capacity_units'].to_dict(),
                                         planner.cfg['capacity']['spread_over_manufacturing'], closures)
    if closures is not None:
        ledger = ledger.copy()
        ledger.closures = CapacityLedger(ledger.capacity, closures=closures).closures
    t0 = time.monotonic()
    qty = u['qty'].to_numpy(dtype=float)
    moq = float(planner.cfg['quantities']['moq_per_market'])
    # Lot membership has already passed market/RDD grouping in the rule cascade.
    from engine.rules.exclusion import forecast_excluded
    eligible = (qty >= moq) | u['last_chance'].to_numpy(dtype=bool)
    for i, lot in u.iterrows():
        ids = lot['pr_ids'].split(',')
        known = all(planner.run_index[planner.rows[p]['run_id']] <= planner.run_index[lot['run_id']] for p in ids)
        confirmed = all(not forecast_excluded(planner.rows[p]['channel_id'], planner.rows[p]['has_order'],
                                              planner.rows[p]['early_buy']) for p in ids)
        if not known or not confirmed or not planner.rdd_span_ok(ids):
            eligible[i] = False
    if len(opts):
        opts = opts[opts.apply(lambda r: eligible[int(r['lot'])] and r['factory'] in
                              planner.certified[u.loc[int(r['lot']), 'article_id']], axis=1)].reset_index(drop=True)
    if not len(opts):
        return dict(weight=float(weight), choice=pd.Series(-1, index=u.index), status='No eligible options',
                    gap_pct=0., objective=0., seconds=time.monotonic()-t0, u=u, opts=opts, priority_proven=True)
    # Each fixed band obeys the core's article/factory/RDD policy. Partitioning is
    # conservative: an unselected anchor can prevent pooling, never widen a span.
    bands = {}
    for run, group in u.groupby('run_id', sort=False):
        for factory in opts['factory'].unique():
            records = [dict(article_id=r.article_id, assigned_factory=factory, earliest_rdd=planner._min_rdd(r.pr_ids.split(',')),
                            pr_ids=r.pr_ids, lot_index=i) for i, r in group.iterrows()
                       if ((opts['lot'] == i) & (opts['factory'] == factory)).any()]
            for k, band in enumerate(planner.mpq_groups(records)):
                for record in band:
                    bands[(record['lot_index'], factory)] = (run, factory, k)
    keys = [bands[(int(r.lot), r.factory)] for r in opts.itertuples()]
    order_ids = {key: i for i, key in enumerate(dict.fromkeys(keys))}
    nopt = len(opts)
    n = nopt + len(order_ids)
    rows, cols, vals, lo, hi = [], [], [], [], []
    def constraint(indices, values, lower=-np.inf, upper=np.inf):
        row = len(lo)
        rows.extend([row]*len(indices)); cols.extend(indices); vals.extend(values)
        lo.append(lower); hi.append(upper)
    lot_options = {i: list(opts.index[opts['lot'] == i]) for i in u.index}
    for ix in lot_options.values():
        if ix: constraint(ix, [1.]*len(ix), upper=1.)
    fw = {}
    for j, opt in opts.iterrows():
        for week, units in opt['alloc']:
            fw.setdefault((opt['factory'], week), []).append((j, float(units)))
    hard = planner.cfg['capacity']['hard_limit_pct']/100
    for (factory, week), parts in fw.items():
        cap = ledger.weekly_limit(factory, week)*hard
        headroom = cap-ledger.units[factory].get(week, 0.)
        if headroom < -1e-6: raise ValueError('Existing commitments exceed the planning capacity ceiling')
        constraint([j for j, _ in parts], [q for _, q in parts], upper=max(0., headroom))
    for key, y in order_ids.items():
        indices = [j for j, k in enumerate(keys) if k == key]
        last = [j for j in indices if bool(u.loc[int(opts.loc[j, 'lot']), 'last_chance'])]
        category = u.loc[int(opts.loc[indices[0], 'lot']), 'category']
        minimum = float(mpq_for(category, planner.cfg['quantities']['mpq']))
        if allow_topup: minimum *= 1-planner.cfg['piggyback']['tolerance_pct']/100
        constraint(indices+[nopt+y], [qty[int(opts.loc[j, 'lot'])] for j in indices]+[-minimum], lower=0.)
        # A *selected* last-chance lot permits the core's warning exception.
        for j in indices:
            if j not in last:
                constraint([j, nopt+y]+last, [1., -1.]+[-1.]*len(last), upper=0.)
    def run(cost):
        A = coo_matrix((vals, (rows, cols)), shape=(len(lo), n)).tocsr()
        result = milp(cost, constraints=LinearConstraint(A, np.asarray(lo), np.asarray(hi)),
                      integrality=np.ones(n), bounds=Bounds(0, 1),
                      options={'time_limit':limit, 'mip_rel_gap':0., 'disp':False})
        if result.x is None or result.status != 0:
            raise RuntimeError(f'Window solver did not prove its priority/assignment result: {result.message}')
        return result
    priority = sorted(u.index, key=lambda i: planner.priority_key(u.loc[i, 'pr_ids'].split(',')))
    for start in range(0, len(priority), 16):
        block = priority[start:start+16]
        cost = np.zeros(n)
        for rank, i in enumerate(block):
            cost[lot_options[i]] = -float(2**(len(block)-rank-1))
        if not cost.any(): continue
        result = run(cost)
        for i in block:
            ix = lot_options[i]
            if ix:
                admitted = float(result.x[ix].sum() > .5)
                constraint(ix, [1.]*len(ix), lower=admitted, upper=admitted)
    oqty = qty[opts['lot'].to_numpy(dtype=int)]
    scale = float(opts['cost'].sum()/oqty.sum())
    late = oqty-opts['on_time_units'].to_numpy()
    w = float(np.clip(weight, 0, 1))
    primary = u['primary_factory'].to_numpy()[opts['lot'].to_numpy(dtype=int)]
    normalized = opts['cost'].to_numpy()/scale
    cost = np.r_[(1-w)*normalized+w*late+1e-7*(normalized+late+(opts['factory'].to_numpy()!=primary)),
                 np.zeros(len(order_ids))]
    result = run(cost)
    selected = opts.index[result.x[:nopt] > .5]
    choice = pd.Series(-1, index=u.index, dtype=int)
    for j in selected: choice.loc[int(opts.loc[j, 'lot'])] = int(j)
    return dict(weight=w, choice=choice, status=result.message, gap_pct=float(result.mip_gap)*100,
                objective=float(result.fun), seconds=time.monotonic()-t0, u=u, opts=opts, priority_proven=True)


class RollingOptimizer(Planner):
    """Same six-rule cascade, optimized routing at each formal window; no future PR lookahead.

    Drafts use the normal read-only preview. Formal windows jointly choose among
    certified factories, an explicit alternative routing policy to the chain.
    Quantity top-ups and final MPQ checks stay in the shared core cascade.
    """
    def __init__(self, data=None, config=None, decisions=None, weight=.5):
        self.weight = float(weight)
        self.optimizer_runs = []
        super().__init__(data=data, config=config, decisions=decisions)

    def _assign(self, lots, po_date):
        run = self.runs.iloc[self.processed+1]
        if not self.calendar.is_window(run['po_execution_date']) or not lots:
            return super()._assign(lots, po_date)
        u = pd.DataFrame([dict(lot_id=f"{run['run_id']}-candidate-{i}", run_id=run['run_id'], article_id=l.article_id,
             category=self.rows[l.pr_ids[0]]['category'], market_destination=l.market,
             primary_factory=self.rows[l.pr_ids[0]]['primary'], pr_ids=','.join(l.pr_ids), last_chance=l.last_chance,
             rule_factory=None, qty=self._qty(l.pr_ids), start=pd.Timestamp(po_date), season=run['season'] if 'season' in run else 'TEST')
             for i, l in enumerate(lots)])
        opts = options(self, u)
        # Respect explicit pull-forward target and its stricter destination headroom.
        for i, lot in enumerate(lots):
            if lot.factory:
                mask = opts['lot'] == i
                keep = (opts['factory'] == lot.factory) & opts.apply(
                    lambda r: self.ledger.utilization_with(r['factory'], po_date, r['mfg'], u.loc[i,'qty'])
                    < self.cfg['capacity']['backup_threshold_pct'] if r['lot'] == i else True, axis=1)
                opts = opts[~mask | keep]
        opts = opts.reset_index(drop=True)
        try:
            s = solve(self, self.weight, u, opts, committed=self.ledger, allow_topup=True)
        except RuntimeError as exc:
            self.optimizer_runs.append(dict(run_id=run['run_id'], fallback=True, reason=str(exc)))
            return super()._assign(lots, po_date)
        self.optimizer_runs.append(dict(run_id=run['run_id'], fallback=False, seconds=s['seconds']))
        ledger = self.ledger.copy()
        placed = {}
        for i in sorted(u.index, key=lambda j:self.priority_key(lots[j].pr_ids)):
            lot = lots[i]; chosen = s['choice'].loc[i]
            factory = s['opts'].loc[chosen, 'factory'] if chosen >= 0 else u.loc[i, 'primary_factory']
            m, t = self.lot_lead_times(lot.pr_ids, factory)
            qty = self._qty(lot.pr_ids)
            before = ledger.utilization(factory, ledger.weeks_for(po_date, m))
            after = ledger.utilization_with(factory, po_date, m, qty)
            warnings = []
            if chosen < 0:
                warnings.append('No feasible priority-preserving assignment meeting capacity and quantity checks; planner review')
            elif after >= self.cfg['capacity']['backup_threshold_pct']:
                warnings.append('Above the 85% soft threshold; within the 100% hard ceiling')
            if chosen >= 0: ledger.add(factory, po_date, m, qty)
            rdd = self._min_rdd(lot.pr_ids)
            placed[id(lot)] = dict(factory=factory, primary=u.loc[i,'primary_factory'], backup=factory!=u.loc[i,'primary_factory'],
                 mfg=m, trans=t, release=rdd-pd.Timedelta(days=m+t), start=pd.Timestamp(po_date), rdd=rdd, qty=qty,
                 status='ok' if chosen >= 0 else 'review', util_before=before, util_after=after,
                 reasons=['Joint factory assignment; priority order fixed before cost/service choice'], warnings=warnings,
                 alternatives=self._alternatives(lot, ledger, po_date, qty) if chosen < 0 else [])
        return ledger, placed

def evaluate_as_is(planner: Planner, u: pd.DataFrame, model: DelayModel, mask: pd.Series | None = None) -> dict:
    """Today's assignments on the same requisitions: each at its supplied factory with its own lead times, starting
    on the PO date of the run it appeared in, everything bought, capacity ignored (as in the baseline evaluation)."""
    mask = pd.Series(True, index=u.index) if mask is None else mask
    ids = [p for s in u.loc[mask.to_numpy(), "pr_ids"] for p in s.split(",")]
    prs = planner.prs.loc[ids]
    po = prs["run_id"].map(planner.runs.set_index("run_id")["po_execution_date"]).map(pd.Timestamp)
    m, t = prs["manufacturing_lead_time"].astype(float), prs["transportation_lead_time"].astype(float)
    arrival = (po + pd.to_timedelta(m + t, unit="D")).dt.normalize()
    slack = (prs["rdd_original"] - arrival).dt.days.astype(float).to_numpy()
    qty = prs["requested_qty"].astype(float).to_numpy()
    f = prs["assigned_factory"].to_numpy()
    mult = prs["assigned_factory"].map(planner.factories["cost_multiplier"].astype(float)).to_numpy()
    cost = float((qty * prs["unit_cost_usd"].astype(float).to_numpy() * mult).sum())
    p = model.p_on_time(f, slack)
    ledger = CapacityLedger(planner.factories["weekly_capacity_units"].to_dict(),
                            planner.cfg["capacity"]["spread_over_manufacturing"])
    for fac, start, mfg, q in zip(f, po, m, qty):
        ledger.add(fac, start, mfg, q)
    tb = ledger.table()
    total = float(qty.sum())
    on_time = float(qty[slack >= 0].sum())
    return {
        "firm_units": total, "units_bought": total, "units_not_bought": 0.0, "bought_pct": 100.0,
        "production_cost_usd": cost, "cost_per_unit_usd": cost / total if total else 0.0,
        "on_time_units": on_time, "on_time_pct_of_bought": on_time / total * 100 if total else 0.0,
        "on_time_pct_of_firm": on_time / total * 100 if total else 0.0,
        "expected_on_time_units": float((qty * p).sum()),
        "expected_on_time_pct_of_bought": float((qty * p).sum()) / total * 100 if total else 0.0,
        "backup_units_pct": float(qty[prs["backup_triggered"].to_numpy().astype(bool)].sum()) / total * 100 if total else 0.0,
        "peak_utilization_pct": float(tb["utilization_pct"].max()) if len(tb) else 0.0,
        "weeks_over_100": int((tb["utilization_pct"] > 100.0001).sum()) if len(tb) else 0,
        "units_in_closed_weeks": 0.0, "orders_below_mpq": None,
    }
