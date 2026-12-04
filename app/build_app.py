"""Build app/index.html: one self-contained page (no install, no internet) that lets you explore the results.

Run:  python app/build_app.py
Reads the CSV files in outputs/tables and writes app/index.html with the numbers embedded, so the page works when you
just double-click it. Nothing in the page is computed from anything but those tables; to refresh the page after a new
run, run this script again.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
T = ROOT / "outputs" / "tables"

METHODS = [("human", "Human agents (BlackEye)", "#257de0"), ("crosscheck", "Cross-check (Lewis)", "#f47230"),
           ("logistic", "Logistic, cleansed labels", "#00b894"), ("huang_precise", "Huang-style, FPR 0.1%", "#f2a600"),
           ("huang_sensitive", "Huang-style, FPR 1%", "#ee7fac")]
POLICIES = [("none", "No recovery (block never lifts)"), ("fixed_1", "Fixed expiry 1 day"), ("fixed_10", "Fixed expiry 10 days"),
            ("fixed_30", "Fixed expiry 30 days"), ("fixed_90", "Fixed expiry 90 days"), ("decay_H3", "Decay, half-life 3 days"),
            ("decay_H10", "Decay, half-life 10 days"), ("probation_flat", "Probation"), ("probation_doubling", "Probation with doubling"),
            ("appeal_1.4pct", "Appeal, 1.4% of people appeal"), ("appeal_10pct", "Appeal, 10% appeal"), ("appeal_30pct", "Appeal, 30% appeal"),
            ("appeal_60pct", "Appeal, 60% appeal"), ("adaptive_5pct", "Adaptive, 5% target"), ("adaptive_10pct", "Adaptive, 10% target"),
            ("adaptive_20pct", "Adaptive, 20% target")]
VARIANTS = {
    "shared_share_0.008": "Shared addresses 0.8% (base 1.6%)", "shared_share_0.032": "Shared addresses 3.2% (base 1.6%)",
    "attacker_share_0.02": "Attackers on 2% of other addresses (base 10%)", "attacker_share_0.2": "Attackers on 20% of other addresses (base 10%)",
    "shared_attack_rate_0.05": "Attacker on 5% of shared addresses (base 2%)", "shared_attack_rate_0.1": "Attacker on 10% of shared addresses (base 2%)",
    "fixed_line_median_days_30": "Fixed lines change hands every 30 days (base 100)", "fixed_line_median_days_300": "Fixed lines change hands every 300 days (base 100)",
    "shared_error_multiplier_0.5": "Shared-address error x0.5 (base x1)", "shared_error_multiplier_2.0": "Shared-address error x2 (base x1)",
    "users_sigma_0.6": "Lighter tail of users per shared address (base sigma 1.0)", "users_sigma_1.4": "Heavier tail of users per shared address (base sigma 1.0)",
    "redetect_delay_days_7": "Caught attacker re-blocked after 7 days of abuse (base 1)", "redetect_delay_days_39": "Caught attacker re-blocked after 39 days of abuse (base 1)"}


def rows(df):
    return json.loads(df.replace({np.nan: None}).to_json(orient="records"))


def build():
    e1 = pd.read_csv(T / "E1_profile.csv")
    e2 = pd.read_csv(T / "E2_release_curves.csv")
    e3 = pd.read_csv(T / "E3_adaptive_vs_fixed.csv")
    e3c = pd.read_csv(T / "E3_fixed_curve_on_test.csv")
    e4 = pd.read_csv(T / "E4_slash24.csv")
    s = pd.read_csv(T / "E5_E6_summary.csv")
    keep = ["method", "policy"]
    for k in ("innocent_user_days_blocked", "innocent_users_affected", "freed_within_7d", "freed_within_1d", "freed_within_30d",
              "attacker_abuse_days_leaked", "innocent_addresses_blocked", "median_days_per_affected", "precision", "recall",
              "innocent_user_days_from_false_flags", "innocent_user_days_from_attacker_addresses"):
        keep += [k, k + "_lo", k + "_hi"] if (k + "_lo") in s.columns else [k]
    sp = T / "E7_sensitivity.csv"
    e7 = pd.read_csv(sp) if sp.exists() else pd.DataFrame()
    gp = T / "E8_gap_tolerance.csv"
    e8 = pd.read_csv(gp) if gp.exists() else pd.DataFrame()
    data = {
        "methods": [{"id": a, "label": b, "color": c} for a, b, c in METHODS],
        "policies": [{"id": a, "label": b} for a, b in POLICIES],
        "variants": [{"id": a, "label": b} for a, b in VARIANTS.items()],
        "e1": rows(e1), "e2": rows(e2[["family", "N", "D", "network_type", "episodes", "leaked_per_episode", "over_per_episode", "reoffence_30d"]]),
        "e3": rows(e3[(e3.D == 1) & (e3.network_type == "all")][["split", "target", "policy", "N", "over_per_episode", "reoffence_30d"]]),
        "e3curve": rows(e3c[e3c.D == 1][["split", "N", "over_per_episode", "reoffence_30d"]]),
        "e4": rows(e4), "e5": rows(s[keep]),
        "e7": rows(e7.assign(ratio_leaked_days=e7.leaked_days / e7.base_leaked_days.clip(lower=1))[["variant", "method", "policy", "ratio_user_days", "ratio_users_affected", "ratio_leaked_days"]]) if len(e7) else [],
        "e8": rows(e8),
    }
    html = (Path(__file__).parent / "template.html").read_text(encoding="utf-8")
    out = Path(__file__).parent / "index.html"
    out.write_text(html.replace("__DATA__", json.dumps(data, separators=(",", ":"))), encoding="utf-8")
    print("written", out, round(out.stat().st_size / 1024), "KB")


if __name__ == "__main__":
    build()
