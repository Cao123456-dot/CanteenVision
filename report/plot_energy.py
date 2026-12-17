"""Optional paper figure. Run after nutrition5k.py with matplotlib installed."""
from pathlib import Path
import csv
import math
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

results = Path(__file__).resolve().parents[1] / "results"
with (results / "energy.csv").open(encoding="utf-8") as f:
    rows = list(csv.DictReader(f))
fields = ("reference_kcal", "app", "group_areas")
data = {k: [float(row[k]) for row in rows] for k in fields}
limit = math.ceil(max(max(v) for v in data.values()) / 100) * 100
plt.rcParams.update({"font.size": 8, "font.family": "DejaVu Sans", "axes.edgecolor": "#77848d",
                     "text.color": "#172727", "axes.labelcolor": "#172727", "axes.linewidth": .55,
                     "xtick.color": "#3f5054", "ytick.color": "#3f5054"})
fig, axes = plt.subplots(1, 2, figsize=(3.55, 2.10), sharey=True)
fig.subplots_adjust(left=.17, right=.98, bottom=.18, top=.86, wspace=.14)
for ax, key, title, color in zip(axes, fields[1:], ["Editable rule", "Category areas"], ["#b84618", "#006a79"]):
    ax.plot([0, limit], [0, limit], color="#697772", linestyle=(0, (3, 2)), linewidth=.75)
    ax.scatter(data["reference_kcal"], data[key], s=6.5, color=color, alpha=.73, linewidth=0)
    ax.set_title(title, fontsize=8.4, fontweight="bold", pad=4)
    ax.set_xlim(-.045*limit, 1.03*limit)
    ax.set_ylim(-.045*limit, 1.03*limit)
    ax.set_aspect("equal")
    ax.xaxis.set_major_locator(MaxNLocator(nbins=3, steps=[1, 2, 2.5, 4, 5, 10]))
    ax.yaxis.set_major_locator(MaxNLocator(nbins=3, steps=[1, 2, 2.5, 4, 5, 10]))
    ax.tick_params(length=2, width=.6, pad=2, labelsize=7)
    ax.spines[["right", "top"]].set_visible(False)
    ax.grid(True, color="#e1e6e4", linewidth=.45)
    ax.set_axisbelow(True)
axes[0].set_ylabel("Estimated kcal", labelpad=3)
fig.text(.57, .025, "Reference kcal", ha="center")
fig.savefig(results / "energy.png", dpi=450, bbox_inches="tight", pad_inches=.025)
