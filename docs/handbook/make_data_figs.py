"""Aggregate charts from the client's data v5 (no row-level records are shown)."""
import sys, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
D = sys.argv[1]
plt.rcParams.update({"font.family": "serif", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
NAVY, ORANGE, GREY, TEAL = "#1f3a5f", "#c8641e", "#9aa3ad", "#2f7f7a"
pr = pd.read_csv(f"{D}/fact_purchase_requisitions.csv")
so = pd.read_csv(f"{D}/fact_sales_orders.csv")
runs = pd.read_csv(f"{D}/fact_mrp_run_log.csv")
fac = pd.read_csv(f"{D}/dim_factory_master.csv")
art = pd.read_csv(f"{D}/dim_article_master.csv")
pr["week"] = pr["run_id"].str[-3:].astype(int)
pr["wholesale"] = pr["channel_id"].astype(str).str.zfill(2) == "01"
pr["has_order"] = pr["pr_id"].isin(so["pr_id"])

# 1. weekly requested units by season
wk = pr.groupby(["week", "season"])["requested_qty"].sum().unstack(fill_value=0)
cols = {"FW25": NAVY, "SS26": TEAL, "FW26": ORANGE, "SS27": GREY}
fig, ax = plt.subplots(figsize=(6.4, 2.5))
for s in [c for c in cols if c in wk]:
    ax.bar(wk.index, wk[s] / 1e3, color=cols[s], label=s, width=0.85)
ax.set_xlabel("MRP week"); ax.set_ylabel("Requested units (thousands)"); ax.legend(frameon=False, ncol=4, fontsize=7)
fig.tight_layout(); fig.savefig("fig/data_weekly_demand.pdf")

# 2. firm weekly demand vs network capacity, by RDD week
firm = pr[~pr["wholesale"] | pr["has_order"]].copy()
firm["rdd_week"] = pd.to_datetime(firm["rdd_original"]).dt.to_period("W").dt.start_time
byw = firm.groupby("rdd_week")["requested_qty"].sum()
cap = fac["weekly_capacity_units"].sum()
fig, ax = plt.subplots(figsize=(6.4, 2.3))
ax.plot(byw.index, byw.values / 1e3, color=NAVY, lw=1.2, label="Firm demand by requested delivery week")
ax.axhline(cap / 1e3, color=ORANGE, ls="--", lw=1.2, label=f"Network capacity ({cap/1e3:.0f}k units/week)")
ax.set_ylabel("Units (thousands)"); ax.legend(frameon=False, fontsize=7); fig.autofmt_xdate()
fig.tight_layout(); fig.savefig("fig/data_demand_vs_capacity.pdf")

# 3. units by market and channel
mk = pr.assign(ch=pr["wholesale"].map({True: "Wholesale", False: "DTC"})).groupby(["market_destination", "ch"])["requested_qty"].sum().unstack(fill_value=0)
mk = mk.loc[mk.sum(axis=1).sort_values(ascending=False).index]
fig, ax = plt.subplots(figsize=(6.4, 2.2))
ax.bar(mk.index, mk["Wholesale"] / 1e6, color=NAVY, label="Wholesale")
ax.bar(mk.index, mk["DTC"] / 1e6, bottom=mk["Wholesale"] / 1e6, color=TEAL, label="DTC")
ax.set_ylabel("Requested units (millions)"); ax.legend(frameon=False, fontsize=7)
fig.tight_layout(); fig.savefig("fig/data_markets.pdf")

# 4. total lead time per article
lt = (art["manufacturing_lead_time"] + art["transportation_lead_time"]).sort_values()
fig, ax = plt.subplots(figsize=(3.1, 2.2))
ax.hist(lt, bins=12, color=NAVY, edgecolor="white")
ax.set_xlabel("Manufacturing + transport (days)"); ax.set_ylabel("Articles")
fig.tight_layout(); fig.savefig("fig/data_leadtime.pdf")

# 5. wholesale order coverage by range version
cov = pr[pr["wholesale"]].groupby("range_version")["has_order"].mean() * 100
fig, ax = plt.subplots(figsize=(3.1, 2.2))
ax.bar(cov.index, cov.values, color=[GREY, TEAL, NAVY][: len(cov)])
for i, v in enumerate(cov.values): ax.text(i, v + 1, f"{v:.1f}%", ha="center", fontsize=7.5)
ax.set_ylim(0, 75); ax.set_xlabel("Range version"); ax.set_ylabel("With an order (%)")
fig.tight_layout(); fig.savefig("fig/data_coverage.pdf")

# numbers quoted in the text
print("network capacity", cap)
print("firm mean weekly (by RDD week)", round(byw.mean()), "weeks above capacity", int((byw > cap).sum()), "of", len(byw))
print("season units", pr.groupby("season")["requested_qty"].sum().to_dict())
print("peak week", wk.sum(axis=1).idxmax(), int(wk.sum(axis=1).max()))
print("coverage", cov.round(1).to_dict())
print(fac[["factory_id", "country", "specialization", "weekly_capacity_units", "mfg_lt_min_days", "mfg_lt_max_days", "trans_lt_min_days", "trans_lt_max_days", "cost_multiplier", "backup_factory"]].to_string())
print("articles by category", art["category"].value_counts().to_dict(), "lt mean", lt.mean().round(1), lt.min(), lt.max())
print("runs by window", runs["buying_window"].value_counts().to_dict(), "seasons", runs["season"].value_counts().to_dict())
