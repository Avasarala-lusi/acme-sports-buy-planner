from copy import deepcopy

import pandas as pd
import pytest

from engine.config import ROOT, load_config
from engine.data_loader import AcmeData, TABLES
from engine.planner import Planner

RAW = ROOT / "data" / "raw"
needs_data = pytest.mark.skipif(
    not all((RAW / f).exists() for f in TABLES.values()),
    reason="input CSVs not present in data/raw",
)


@pytest.fixture(scope="session")
def planner():
    from engine.output import get_planner
    return get_planner()


def small_planner(quantities=(1200,), rdds=None, mfg=7, capacity=10000, last_chance=False):
    rdds = rdds or ["2026-01-21"] * len(quantities)
    runs = pd.DataFrame([
        dict(run_id=f"R{i}", week_number=i, po_execution_date=pd.Timestamp(d),
             mrp_freeze_datetime_utc=pd.Timestamp(d) - pd.Timedelta(days=3))
        for i, d in enumerate(["2026-01-07", "2026-01-14", "2026-01-21", "2026-01-28", "2026-02-11"], 1)
    ])
    prs = pd.DataFrame([
        dict(pr_id=f"P{i}", run_id="R1", article_id="A", market_destination="US", channel_id="01",
             customer_id=f"C{i}", size_id="M", requested_qty=q, rdd_original=pd.Timestamp(rdds[i]),
             mrp_run_date=pd.Timestamp("2026-01-04"), assigned_factory="F", backup_triggered=False,
             manufacturing_lead_time=mfg, transportation_lead_time=0)
        for i, q in enumerate(quantities)
    ])
    tables = dict(
        runs=runs,
        prs=prs,
        articles=pd.DataFrame([dict(article_id="A", category="apparel", unit_cost_usd=1,
                                    early_buy_flag=False, last_chance_flag=last_chance,
                                    primary_factory="F", backup_factory=None)]),
        factories=pd.DataFrame([dict(factory_id="F", backup_factory=None, weekly_capacity_units=capacity,
                                     cost_multiplier=1, mfg_lt_min_days=mfg, mfg_lt_max_days=mfg,
                                     trans_lt_min_days=0, trans_lt_max_days=0)]),
        cert_matrix=pd.DataFrame([dict(article_id="A", factory_id="F", is_certified=True)]),
        sales_orders=pd.DataFrame([dict(pr_id=f"P{i}", net_sales_value=100 + i) for i in range(len(quantities))]),
    )
    return Planner(AcmeData(tables), deepcopy(load_config()))
