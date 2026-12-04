"""Summaries of the simulation grids: mean and 95% interval across seeds, paired differences, sensitivity ratios.

Run:  python main_sim/aggregate.py
Reads runs_main/main/seed_*.csv and runs_main/sens_*/seed_*.csv; writes outputs/tables/E5_E6_summary.csv,
E5_headline.csv, E6_paired_vs_none.csv, E5_paired_methods.csv, E7_sensitivity.csv.
Intervals are t-intervals over seeds (each seed is one simulated world). Paired differences subtract within a seed,
because every method and policy sees the same world.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "runs_main"
OUT = ROOT / "outputs" / "tables"

METRICS = ["innocent_user_days_blocked", "innocent_users_affected", "median_days_per_affected", "freed_within_1d",
           "freed_within_7d", "freed_within_30d", "innocent_addresses_blocked", "attacker_abuse_days_leaked",
           "attacker_abuse_days_caught", "attacker_blocked_days_without_abuse",
           "innocent_user_days_from_false_flags", "innocent_user_days_from_attacker_addresses",
           "innocent_users_affected_by_false_flags", "innocent_users_affected_by_attacker_addresses", "attacker_addresses_blocked_share",
           "delay_to_block_days", "precision", "recall"]
METHOD_ORDER = ["human", "crosscheck", "logistic", "huang_precise", "huang_sensitive"]


def load(folder):
    files = sorted(Path(folder).glob("seed_*.csv"))
    if not files:
        raise FileNotFoundError(folder)
    return pd.concat([pd.read_csv(f) for f in files], ignore_index=True)


def ci(x):
    x = np.asarray(x, dtype=float)
    x = x[~np.isnan(x)]
    n = len(x)
    if n < 2:
        return (float(x.mean()) if n else np.nan, np.nan, np.nan, n)
    m, se = x.mean(), x.std(ddof=1) / np.sqrt(n)
    h = stats.t.ppf(0.975, n - 1) * se
    return float(m), float(m - h), float(m + h), n


def summary(df, metrics=METRICS):
    rows = []
    for (m, p), g in df.groupby(["method", "policy"], sort=False):
        row = {"method": m, "policy": p, "seeds": g["seed"].nunique()}
        for k in metrics:
            mean, lo, hi, _ = ci(g[k])
            row[k] = mean
            row[k + "_lo"] = lo
            row[k + "_hi"] = hi
        rows.append(row)
    return pd.DataFrame(rows)


def paired_vs_none(df):
    rows = []
    base = df[df.policy == "none"].set_index(["method", "seed"])
    for (m, p), g in df[df.policy != "none"].groupby(["method", "policy"], sort=False):
        g = g.set_index("seed")
        b = base.loc[m].loc[g.index]
        row = {"method": m, "policy": p}
        for k in ("innocent_user_days_blocked", "innocent_users_affected", "attacker_abuse_days_leaked"):
            d = g[k].to_numpy() - b[k].to_numpy()
            mean, lo, hi, _ = ci(d)
            row[f"{k}_change"], row[f"{k}_change_lo"], row[f"{k}_change_hi"] = mean, lo, hi
        r = g["innocent_user_days_blocked"].to_numpy() / np.maximum(b["innocent_user_days_blocked"].to_numpy(), 1)
        row["user_days_share_of_none"] = float(r.mean())
        rows.append(row)
    return pd.DataFrame(rows)


def paired_methods(df, policy="none", ref="logistic"):
    rows = []
    d = df[df.policy == policy].pivot(index="seed", columns="method", values="innocent_user_days_blocked")
    for m in METHOD_ORDER:
        if m == ref or m not in d.columns:
            continue
        ratio = d[m] / d[ref]
        mean, lo, hi, _ = ci(ratio)
        rows.append({"policy": policy, "method": m, "reference": ref, "ratio_user_days": mean, "lo": lo, "hi": hi})
    return pd.DataFrame(rows)


def sensitivity(base):
    rows = []
    b = summary(base, ["innocent_user_days_blocked", "innocent_users_affected", "attacker_abuse_days_leaked"])
    for d in sorted(RUNS.glob("sens_*")):
        if not list(d.glob("seed_*.csv")):
            continue
        s = summary(load(d), ["innocent_user_days_blocked", "innocent_users_affected", "attacker_abuse_days_leaked"])
        for _, r in s.iterrows():
            ref = b[(b.method == r["method"]) & (b.policy == r["policy"])]
            if ref.empty:
                continue
            ref = ref.iloc[0]
            rows.append({"variant": d.name[5:], "method": r["method"], "policy": r["policy"],
                         "user_days": r["innocent_user_days_blocked"], "base_user_days": ref["innocent_user_days_blocked"],
                         "ratio_user_days": r["innocent_user_days_blocked"] / max(ref["innocent_user_days_blocked"], 1),
                         "users_affected": r["innocent_users_affected"], "base_users_affected": ref["innocent_users_affected"],
                         "ratio_users_affected": r["innocent_users_affected"] / max(ref["innocent_users_affected"], 1),
                         "leaked_days": r["attacker_abuse_days_leaked"], "base_leaked_days": ref["attacker_abuse_days_leaked"]})
    return pd.DataFrame(rows)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    base = load(RUNS / "main")
    n = base["seed"].nunique()
    print("seeds in main grid:", n)
    s = summary(base)
    s.round(4).to_csv(OUT / "E5_E6_summary.csv", index=False)
    s[s.policy == "none"].round(4).to_csv(OUT / "E5_headline.csv", index=False)
    paired_vs_none(base).round(4).to_csv(OUT / "E6_paired_vs_none.csv", index=False)
    pd.concat([paired_methods(base, p) for p in ("none", "fixed_10", "adaptive_10pct")]).round(4).to_csv(
        OUT / "E5_paired_methods.csv", index=False)
    sens = sensitivity(base)
    if len(sens):
        sens.round(4).to_csv(OUT / "E7_sensitivity.csv", index=False)
        print("sensitivity variants:", sens["variant"].nunique())


if __name__ == "__main__":
    main()
