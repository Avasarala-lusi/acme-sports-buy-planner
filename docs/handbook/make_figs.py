"""Charts for the handbook, drawn only from figures published in the repo's release docs."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams.update({"font.family": "serif", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
NAVY, ORANGE, GREY = "#1f3a5f", "#c8641e", "#9aa3ad"

# docs/core_forecast_release.md: selection WAPE (origins 40-64) vs final period (weeks 84-100)
m = ["Stage average\n(default)", "Gradient\nboosting", "XGBoost", "Random\nForest", "Extra\nTrees", "SARIMAX", "Same week\nlast year", "4-week\naverage"]
sel = [34.80, 32.10, 32.82, 35.05, 36.99, 45.48, 34.04, 87.81]
fin = [22.52, 28.43, 30.57, 28.71, 28.31, 25.81, 33.82, 36.56]
fig, ax = plt.subplots(figsize=(6.4, 2.6))
x = range(len(m)); w = 0.38
ax.bar([i - w/2 for i in x], sel, w, color=GREY, label="Selection period (origins 40-64)")
ax.bar([i + w/2 for i in x], fin, w, color=NAVY, label="Final period (weeks 84-100)")
for i, v in enumerate(fin): ax.text(i + w/2, v + 1, f"{v:.1f}", ha="center", fontsize=7)
ax.set_xticks(list(x)); ax.set_xticklabels(m, fontsize=7); ax.set_ylabel("WAPE (%)"); ax.legend(frameon=False, fontsize=7)
ax.set_ylim(0, 95); fig.tight_layout(); fig.savefig("fig/forecast_wape.pdf")

# docs/optimizer_benchmark_release.md: measured v5 results, Nov 5
labels = ["Eligible units\nplanned on time (%)", "Cost per\nbought unit ($)", "Units at backup\nfactories (%)"]
rule = [38.76, 89.55, 11.50]; opt = [44.28, 86.44, 59.01]
fig, axs = plt.subplots(1, 3, figsize=(6.4, 2.2))
for a, lab, r, o in zip(axs, labels, rule, opt):
    a.bar(["Rule\nengine", "Optimizer\n(w = 0.25)"], [r, o], color=[GREY, NAVY], width=0.6)
    for i, v in enumerate([r, o]): a.text(i, v * 1.02, f"{v:.2f}", ha="center", fontsize=7.5)
    a.set_title(lab, fontsize=8); a.set_ylim(0, max(r, o) * 1.25); a.tick_params(labelsize=7)
fig.tight_layout(); fig.savefig("fig/optimizer_results.pdf")

# units: bought / late / unbought, same eligible population (12,561,265 units)
fig, ax = plt.subplots(figsize=(6.4, 1.6))
for row, (name, bought, late, unb) in enumerate([("Rule engine", 6481756, 1613534, 6079509), ("Optimizer", 7267986, 1705252, 5293279)]):
    ax.barh(row, bought / 1e6, color=NAVY); ax.barh(row, unb / 1e6, left=bought / 1e6, color=GREY)
    ax.text(bought / 2e6, row, f"bought {bought/1e6:.2f}M (late {late/1e6:.2f}M)", ha="center", va="center", color="white", fontsize=7)
    ax.text(bought / 1e6 + unb / 2e6, row, f"unbought {unb/1e6:.2f}M", ha="center", va="center", fontsize=7)
ax.set_yticks([0, 1]); ax.set_yticklabels(["Rule engine", "Optimizer"]); ax.invert_yaxis(); ax.set_xlabel("Million units of firm demand")
fig.tight_layout(); fig.savefig("fig/optimizer_units.pdf")
print("ok")
