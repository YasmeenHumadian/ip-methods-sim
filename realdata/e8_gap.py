"""E8, real-data part: do the E2 and E3 results survive treating a missing day as a release (tolerance 0) or
bridging two missing days (tolerance 2), instead of the base 1?

Run:  python realdata/e8_gap.py       Writes outputs/tables/E8_gap_tolerance.csv
Needs data/derived/episodes_g0.npz and episodes_g2.npz (python realdata/build_tables.py makes them; not committed).
"""
import csv
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from realdata.adaptive import run_split  # noqa: E402
from realdata.e1_e2 import load  # noqa: E402
from realdata.release_rules import prepare, simulate, summarise  # noqa: E402


def main():
    out = []
    for g in (0, 1, 2):
        cfg, table, types, first, last_day, w_end = load(g)
        P = prepare(table, w_end, last_day)
        L = table["end"].astype(int) - table["start"].astype(int) + 1
        done = (~table["censored"]) & (table["start"] <= w_end)
        row = {"gap_tolerance": g, "episodes": int(len(table)), "median_days": float(np.median(L[done])),
               "share_30_days_or_more": float((L[done] >= 30).mean())}
        for N in (1, 10, 30):
            s = summarise(P, simulate(P, "B", N, 1), np.ones(P.n, dtype=bool))
            row[f"B_N{N}_over_per_episode"] = s["over_per_episode"]
            row[f"B_N{N}_reoffence_30d"] = s["reoffence_30d"]
        rd = cfg["real_data"]
        targets = cfg["recovery"]["adaptive"]["reoffence_targets"]
        rows, _, _ = run_split("main", table, types, first, last_day, rd["train_end"], rd["test_start"], rd["test_end"], targets, 1)
        for t in targets:
            a = next(r for r in rows if r["target"] == t and r["policy"] == "adaptive_cost_balanced" and r["network_type"] == "all")
            f = next(r for r in rows if r["target"] == t and r["policy"] == "fixed_from_training" and r["network_type"] == "all")
            row[f"adaptive_{int(t * 100)}_over"] = a["over_per_episode"]
            row[f"adaptive_{int(t * 100)}_reoffence"] = a["reoffence_30d"]
            row[f"fixed_{int(t * 100)}_N"] = f["N"]
            row[f"fixed_{int(t * 100)}_over"] = f["over_per_episode"]
            row[f"fixed_{int(t * 100)}_reoffence"] = f["reoffence_30d"]
        out.append(row)
        print(g, {k: (round(v, 3) if isinstance(v, float) else v) for k, v in row.items()}, flush=True)
    path = ROOT / "outputs" / "tables" / "E8_gap_tolerance.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        for r in out:
            w.writerow({k: (round(v, 5) if isinstance(v, float) else v) for k, v in r.items()})


if __name__ == "__main__":
    main()
