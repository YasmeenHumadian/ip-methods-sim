"""Figure for E3: adaptive vs fixed release rule, each tested on days the adaptive rule never saw.

x: over-blocked days per episode (cost, log scale); y: share of released addresses listed again within 30 days
(risk). Closer to the bottom-left is better. Grey line: one fixed N for everybody (family B), N from 0 to 365.
Markers: the two adaptive rules at their 5%, 10% and 20% training targets. Run: python realdata/figures_e3.py
"""
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import NullFormatter  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
T = ROOT / "outputs" / "tables"
INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8.5, "axes.edgecolor": MUTED, "axes.labelcolor": INK,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titlesize": 9, "axes.titleweight": "bold", "axes.titlelocation": "left"})
POLICY = {"adaptive_each_key": ("#f47230", "o", "Adaptive: every key meets the target"),
          "adaptive_cost_balanced": ("#257de0", "s", "Adaptive: cost balanced")}
TITLE = {"main": "Train to 1 Dec 2025, test 2 Dec 2025 – 1 Nov 2026", "earlier_year": "Train to 1 Dec 2024, test 2 Dec 2024 – 1 Dec 2025"}


def main():
    curve = list(csv.DictReader(open(T / "E3_fixed_curve_on_test.csv")))
    rows = [r for r in csv.DictReader(open(T / "E3_adaptive_vs_fixed.csv")) if r["network_type"] == "all" and r["D"] == "1"]
    fig, axes = plt.subplots(1, 2, figsize=(8.4, 3.5), sharey=True)
    for ax, split in zip(axes, ("main", "earlier_year")):
        c = [r for r in curve if r["split"] == split and r["D"] == "1" and int(r["N"]) >= 1]
        ax.plot([float(r["over_per_episode"]) for r in c], [100 * float(r["reoffence_30d"]) for r in c],
                color="#8a8a8a", linewidth=1.8, label="One fixed N for everyone")
        for pol, (col, mk, lab) in POLICY.items():
            rr = [r for r in rows if r["split"] == split and r["policy"] == pol]
            ax.plot([float(r["over_per_episode"]) for r in rr], [100 * float(r["reoffence_30d"]) for r in rr], linestyle="none",
                    marker=mk, color=col, markersize=7, markeredgecolor="white", markeredgewidth=1, label=lab)
            if pol == "adaptive_cost_balanced":
                for r in rr:
                    ax.annotate(f'{int(float(r["target"]) * 100)}%', (float(r["over_per_episode"]), 100 * float(r["reoffence_30d"])),
                                textcoords="offset points", xytext=(7, 6), fontsize=7.5, color=INK)
        ax.set_xscale("log")
        ax.set_xlim(4, 40)
        ax.set_ylim(0, 30)
        ax.xaxis.set_minor_formatter(NullFormatter())
        ax.set_xticks([5, 10, 20, 40])
        ax.set_xticklabels(["5", "10", "20", "40"])
        ax.set_xlabel("Over-blocked days per episode")
        ax.grid(True, color=GRID, linewidth=0.6)
        ax.set_axisbelow(True)
        ax.set_title(TITLE[split], fontsize=8.2)
    axes[0].set_ylabel("Released addresses listed again within 30 days (%)")
    axes[0].legend(frameon=False, fontsize=7.2, loc="upper right")
    fig.tight_layout()
    fig.savefig(ROOT / "outputs" / "figures" / "E3_adaptive_vs_fixed.png", dpi=220)


if __name__ == "__main__":
    main()
