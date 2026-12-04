"""Figures for E1 and E2 from the saved tables.

Run:   python realdata/figures_e1_e2.py
Colour follows the thing measured, in a fixed order: home ISP blue, mobile orange, cloud aqua, other grey;
rule family A orange, family B blue. Palette checked with the dataviz validator (CVD-safe; the orange and aqua
fall under 3:1 contrast on white, so every line is also direct-labelled and the numbers are in the CSV files).
"""

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TABLES = ROOT / "outputs" / "tables"
FIGS = ROOT / "outputs" / "figures"

INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"
TYPE_COLOUR = {"home_isp": "#257de0", "mobile": "#f47230", "cloud": "#00b894", "other": "#8a8a8a"}
TYPE_LABEL = {"home_isp": "Home ISP", "mobile": "Mobile", "cloud": "Cloud", "other": "Other"}
FAMILY_COLOUR = {"A": "#f47230", "B": "#257de0"}
FAMILY_LABEL = {"A": "A: N days after listing", "B": "B: N quiet days"}

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 8.5, "axes.edgecolor": MUTED, "axes.labelcolor": INK,
    "xtick.color": MUTED, "ytick.color": MUTED, "text.color": INK, "axes.spines.top": False,
    "axes.spines.right": False, "axes.titlesize": 9, "axes.titleweight": "bold", "axes.titlelocation": "left",
})


def style(ax):
    ax.grid(True, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)


def e1_figure():
    z = np.load(TABLES / "_e1_curves.npz")
    fig, axes = plt.subplots(1, 2, figsize=(7.6, 3.3))
    ax = axes[0]
    x = z["len_x"]
    for t in TYPE_COLOUR:
        ax.plot(x, z[f"len_{t}"], color=TYPE_COLOUR[t], linewidth=1.8, label=TYPE_LABEL[t])
    ax.set_xscale("log"), ax.set_yscale("log")
    ax.set_xlim(1, 365), ax.set_ylim(1e-3, 1.05)
    ax.set_xlabel("Days listed in one episode (x)")
    ax.set_ylabel("Share of episodes lasting at least x days")
    ax.set_title("How long addresses stay abusive")
    style(ax)
    ax = axes[1]
    xr = z["ret_x"]
    for t in TYPE_COLOUR:
        ax.plot(xr, z[f"ret_{t}"], color=TYPE_COLOUR[t], linewidth=1.8, label=TYPE_LABEL[t])
    ax.set_xscale("symlog", linthresh=10)
    ax.set_xlim(0, 365), ax.set_ylim(0, 1)
    ax.set_xticks([0, 1, 3, 10, 30, 100, 365])
    ax.set_xticklabels(["0", "1", "3", "10", "30", "100", "365"])
    ax.set_xlabel("Days since the episode ended (x)")
    ax.set_ylabel("Share of episodes followed by a return")
    ax.set_title("How soon they come back")
    style(ax)
    for ax_ in axes:
        ax_.legend(frameon=False, loc="upper right" if ax_ is axes[0] else "lower right", fontsize=8)
    fig.tight_layout()
    FIGS.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGS / "E1_profile.png", dpi=220)
    plt.close(fig)


def e2_data():
    rows = list(csv.DictReader(open(TABLES / "E2_release_curves.csv")))
    out = {}
    for r in rows:
        if r["network_type"] != "all":
            continue
        key = (r["family"], int(r["D"]))
        out.setdefault(key, []).append((int(r["N"]), float(r["leaked_per_episode"]),
                                         float(r["over_per_episode"]), float(r["reoffence_30d"])))
    return {k: np.array(sorted(v)) for k, v in out.items()}


def e2_figure():
    d = e2_data()
    fig, axes = plt.subplots(1, 3, figsize=(9.6, 3.3))
    # (a) over-blocked days
    ax = axes[0]
    for fam in "AB":
        a = d[(fam, 1)]
        a = a[a[:, 0] >= 1]
        ax.plot(a[:, 0], a[:, 2], color=FAMILY_COLOUR[fam], linewidth=1.8, label=FAMILY_LABEL[fam])
    ax.set_xscale("log"), ax.set_yscale("log")
    ax.set_ylim(0.1, 200)
    ax.set_xlabel("Release rule N (days)")
    ax.set_ylabel("Over-blocked days per episode")
    ax.set_title("Cost: days blocked after the abuse stops")
    style(ax)
    # (b) leaked days; detection delay by line style
    ax = axes[1]
    styles = {1: "-", 7: "--", 39: ":"}
    for fam in "AB":
        for D in (1, 7, 39):
            a = d[(fam, D)]
            a = a[a[:, 0] >= 1]
            ax.plot(a[:, 0], a[:, 1], color=FAMILY_COLOUR[fam], linewidth=1.6, linestyle=styles[D],
                    label=f"{fam}, detection {D} d")
    ax.set_xscale("log")
    ax.set_ylim(0, 12.5)
    ax.set_xlabel("Release rule N (days)")
    ax.set_ylabel("Leaked abuse days per episode")
    ax.set_title("Cost: abuse days left unblocked")
    style(ax)
    ax.legend(frameon=False, fontsize=6.8, loc="upper right", ncol=1)
    # (c) re-offence
    ax = axes[2]
    for fam in "AB":
        a = d[(fam, 1)]
        a = a[a[:, 0] >= 1]
        ax.plot(a[:, 0], a[:, 3] * 100, color=FAMILY_COLOUR[fam], linewidth=1.8, label=FAMILY_LABEL[fam])
    ax.set_xscale("log")
    ax.set_ylim(0, 100)
    ax.set_xlabel("Release rule N (days)")
    ax.set_ylabel("Released addresses listed again within 30 days (%)")
    ax.set_title("Risk: they come back")
    style(ax)
    ax.legend(frameon=False, fontsize=7.5, loc="upper right")
    for ax_ in axes:
        ax_.set_xticks([1, 3, 10, 30, 100, 365])
        ax_.set_xticklabels(["1", "3", "10", "30", "100", "365"])
        ax_.set_xlim(1, 365)
    axes[0].legend(frameon=False, fontsize=7.5, loc="upper left")
    fig.tight_layout()
    fig.savefig(FIGS / "E2_cost_of_recovering_early.png", dpi=220)
    plt.close(fig)


if __name__ == "__main__":
    e1_figure()
    e2_figure()
    print("figures written to", FIGS)
