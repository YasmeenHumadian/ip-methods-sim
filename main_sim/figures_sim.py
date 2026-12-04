"""Figures for E6 (methods x policies) and E7 (sensitivity).

Run:  python main_sim/figures_sim.py     Needs outputs/tables/E5_E6_summary.csv (and E7_sensitivity.csv for the second figure).
Method colours follow the validated categorical order (blue, orange, aqua, yellow, magenta), always in the same order.
Four of them are under 3:1 contrast on white, so each method also keeps a fixed position within every row and the
numbers are in the CSV files. Dots are means over seeds; bars are 95% intervals.
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
T = ROOT / "outputs" / "tables"
F = ROOT / "outputs" / "figures"
INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "axes.edgecolor": MUTED, "axes.labelcolor": INK,
                     "xtick.color": MUTED, "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titlesize": 8.5, "axes.titleweight": "bold", "axes.titlelocation": "left"})
METHODS = [("human", "Human agents (BlackEye)", "#257de0"), ("crosscheck", "Cross-check (Lewis)", "#f47230"),
           ("logistic", "Logistic, cleansed labels", "#00b894"), ("huang_precise", "Huang-style, FPR 0.1%", "#f2a600"),
           ("huang_sensitive", "Huang-style, FPR 1%", "#ee7fac")]
POLICIES = [("none", "No recovery"), ("fixed_1", "Fixed expiry 1 d"), ("fixed_10", "Fixed expiry 10 d"),
            ("fixed_30", "Fixed expiry 30 d"), ("fixed_90", "Fixed expiry 90 d"), ("decay_H3", "Decay, half-life 3 d"),
            ("decay_H10", "Decay, half-life 10 d"), ("probation_flat", "Probation"), ("probation_doubling", "Probation, doubling"),
            ("appeal_1.4pct", "Appeal, 1.4% appeal"), ("appeal_10pct", "Appeal, 10% appeal"), ("appeal_30pct", "Appeal, 30% appeal"),
            ("appeal_60pct", "Appeal, 60% appeal"), ("adaptive_5pct", "Adaptive, 5% target"), ("adaptive_10pct", "Adaptive, 10% target"),
            ("adaptive_20pct", "Adaptive, 20% target")]
GROUPS = [1, 5, 7, 9, 13]          # a thin rule above these rows


def style(ax):
    ax.grid(True, axis="x", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)


def e6():
    s = pd.read_csv(T / "E5_E6_summary.csv")
    fig, axes = plt.subplots(1, 3, figsize=(10.2, 6.4), sharey=True)
    panels = [("innocent_user_days_blocked", "Innocent user-days blocked", True),
              ("freed_within_7d", "Freed within 7 days (share)", False),
              ("attacker_abuse_days_leaked", "Abuse days left unblocked", False)]
    off = np.linspace(-0.32, 0.32, len(METHODS))
    for ax, (key, title, logx) in zip(axes, panels):
        for mi, (m, label, col) in enumerate(METHODS):
            for pi, (p, _) in enumerate(POLICIES):
                r = s[(s.method == m) & (s.policy == p)]
                if r.empty:
                    continue
                r = r.iloc[0]
                y = pi + off[mi]
                lo, hi = r[key + "_lo"], r[key + "_hi"]
                if not np.isnan(lo):
                    ax.plot([lo, hi], [y, y], color=col, linewidth=1.1, alpha=0.9, solid_capstyle="butt")
                ax.plot(r[key], y, marker="o", color=col, markersize=3.6, markeredgecolor="white", markeredgewidth=0.4,
                        label=label if pi == 0 else None)
        if logx:
            ax.set_xscale("log")
        elif key == "attacker_abuse_days_leaked":
            ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v / 1000:.0f}k"))
        for g in GROUPS:
            ax.axhline(g - 0.5, color=GRID, linewidth=0.8)
        ax.set_title(title)
        style(ax)
    axes[0].set_yticks(range(len(POLICIES)))
    axes[0].set_yticklabels([lab for _, lab in POLICIES])
    axes[0].set_ylim(len(POLICIES) - 0.5, -0.5)
    axes[1].set_xlim(0, 1)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", ncol=5, frameon=False, fontsize=7.8, bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    F.mkdir(parents=True, exist_ok=True)
    fig.savefig(F / "E6_methods_by_policies.png", dpi=200)
    plt.close(fig)


VARIANT_LABELS = {
    "shared_share_0.008": "Shared addresses 0.8% (base 1.6%)", "shared_share_0.032": "Shared addresses 3.2% (base 1.6%)",
    "attacker_share_0.02": "Attackers on 2% of other addresses (base 10%)", "attacker_share_0.2": "Attackers on 20% of other addresses (base 10%)",
    "shared_attack_rate_0.05": "Attacker on 5% of shared addresses (base 2%)", "shared_attack_rate_0.1": "Attacker on 10% of shared addresses (base 2%)",
    "fixed_line_median_days_30": "Fixed lines change hands every 30 d (base 100)", "fixed_line_median_days_300": "Fixed lines change hands every 300 d (base 100)",
    "shared_error_multiplier_0.5": "Shared-address error x0.5 (base x1)", "shared_error_multiplier_2.0": "Shared-address error x2 (base x1)",
    "users_sigma_0.6": "Lighter tail of users per shared address (base sigma 1.0)", "users_sigma_1.4": "Heavier tail of users per shared address (base sigma 1.0)",
    "redetect_delay_days_7": "Caught attacker re-blocked after 7 days of abuse (base 1)", "redetect_delay_days_39": "Caught attacker re-blocked after 39 days of abuse (base 1)",
}


def e7():
    path = T / "E7_sensitivity.csv"
    if not path.exists():
        return
    s = pd.read_csv(path)
    s["ratio_leaked_days"] = s.leaked_days / s.base_leaked_days.clip(lower=1)
    order = [v for v in VARIANT_LABELS if v in set(s.variant)]
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.8), sharey=True)
    off = np.linspace(-0.3, 0.3, len(METHODS))
    for ax, (policy, title, col_, what) in zip(axes, [("none", "No recovery", "ratio_user_days", "innocent user-days"),
                                           ("fixed_1", "Fixed expiry 1 day", "ratio_leaked_days", "abuse days left unblocked")]):
        for mi, (m, label, col) in enumerate(METHODS):
            for vi, v in enumerate(order):
                r = s[(s.variant == v) & (s.method == m) & (s.policy == policy)]
                if r.empty:
                    continue
                ax.plot(r.iloc[0][col_], vi + off[mi], marker="o", color=col, markersize=4,
                        markeredgecolor="white", markeredgewidth=0.4, label=label if vi == 0 else None)
        ax.axvline(1, color=MUTED, linewidth=0.9)
        ax.set_xscale("log")
        ax.set_xlim(0.15, 2.8)
        ax.set_title(f"{title}: {what}", fontsize=9)
        ax.xaxis.set_major_locator(matplotlib.ticker.FixedLocator([0.2, 0.5, 1, 2]))
        ax.xaxis.set_major_formatter(matplotlib.ticker.FixedFormatter(["0.2", "0.5", "1", "2"]))
        ax.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
        ax.set_xlabel("Ratio to the base setting (1 = no change)")
        style(ax)
        for g in range(1, len(order)):
            if g % 2 == 0:
                ax.axhline(g - 0.5, color=GRID, linewidth=0.8)
    axes[0].set_yticks(range(len(order)))
    axes[0].set_yticklabels([VARIANT_LABELS[v] for v in order])
    axes[0].set_ylim(len(order) - 0.5, -0.5)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", ncol=5, frameon=False, fontsize=7.8, bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(F / "E7_sensitivity.png", dpi=200)
    plt.close(fig)


if __name__ == "__main__":
    e6()
    e7()
    print("figures written")
