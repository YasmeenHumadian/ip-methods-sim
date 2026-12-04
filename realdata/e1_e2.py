"""E1 and E2 on the real data.

E1  How long do real addresses stay abusive, and how often do they come back, by network type?
E2  What does each fixed release rule cost in over-blocked and leaked days, and how often do
    released addresses re-offend?

Run:   python realdata/e1_e2.py       (needs data/derived/episodes_g1.npz and network_type.npz)
Writes outputs/tables/E1_profile.csv, E1_return_curve.csv, E2_release_curves.csv and
outputs/figures/E1_profile.png, E2_cost_of_recovering_early.png
"""

import csv
import datetime as dt
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from main_sim.config import load_config  # noqa: E402
from realdata.episodes import load_episodes  # noqa: E402
from realdata.network_type import TYPES, lookup  # noqa: E402
from realdata.release_rules import prepare, simulate, summarise  # noqa: E402

TABLES = ROOT / "outputs" / "tables"
FIGS = ROOT / "outputs" / "figures"

GRID_B = [0, 1, 2, 3, 5, 7, 10, 14, 21, 30, 45, 60, 90, 180, 365]
GRID_A = [1, 2, 3, 5, 7, 10, 14, 21, 30, 45, 60, 90, 180, 365]
DELAYS = [1, 7, 39]          # detection delay D: base 1 day; 7 and 39 (about BlackEye's 39.4) as checks
BASE_D = 1


def day_index(first, day):
    return (day - first).days


def load(gap=1):
    cfg = load_config()
    table, info = load_episodes(ROOT / "data" / "derived" / f"episodes_g{gap}.npz")
    first = dt.date.fromisoformat(info["first"])
    last_day = day_index(first, dt.date.fromisoformat(info["last"]))
    w_end = day_index(first, cfg["real_data"]["test_end"])
    z = np.load(ROOT / "data" / "derived" / "network_type.npz")
    types = lookup(table["ip"], z["ip"], z["type"])
    return cfg, table, types, first, last_day, w_end


def e1(table, types, last_day, w_end):
    s = table["start"].astype(np.int32)
    e = table["end"].astype(np.int32)
    L = e - s + 1
    ip = table["ip"]
    has_next = np.zeros(len(ip), dtype=bool)
    has_next[:-1] = ip[:-1] == ip[1:]
    ns = np.zeros(len(ip), dtype=np.int32)
    ns[:-1] = s[1:]
    gap = np.where(has_next, ns - e - 1, -1)
    done = (~table["censored"]) & (s <= w_end)
    follow = done & (e + RETURN <= last_day)      # a full 30 days of later list exists
    rows = []
    for name, mask in [("all", np.ones(len(ip), dtype=bool))] + [(t, types == k) for k, t in enumerate(TYPES)]:
        m = mask & done
        addr_mask = mask & (s <= w_end)
        n_addr = len(np.unique(ip[addr_mask]))
        per_addr = np.bincount(np.unique(ip[addr_mask], return_inverse=True)[1])
        f = mask & follow
        first_ep = f & (table["idx"] == 1)
        rows.append({
            "network_type": name,
            "addresses": n_addr,
            "completed_episodes": int(m.sum()),
            "median_days": float(np.median(L[m])),
            "p90_days": float(np.percentile(L[m], 90)),
            "share_30_days_or_more": float((L[m] >= 30).mean()),
            "episodes_per_address": float(per_addr.mean()),
            "share_addresses_2plus_episodes": float((per_addr >= 2).mean()),
            "returned_within_30d_after_any_episode": float(((gap[f] >= 0) & (gap[f] <= RETURN - 1)).mean()),
            "returned_within_30d_after_first_episode": float(((gap[first_ep] >= 0) & (gap[first_ep] <= RETURN - 1)).mean()),
        })
    # return curve: share of episodes followed by a return within x days, with a full year of follow-up
    curve_mask = done & (e + 365 <= last_day)
    xs = list(range(0, 366))
    curve = {"x": xs}
    for name, mask in [("all", np.ones(len(ip), dtype=bool))] + [(t, types == k) for k, t in enumerate(TYPES)]:
        g = gap[mask & curve_mask]
        ok = g >= 0
        counts = np.bincount(np.minimum(g[ok], 365), minlength=366).cumsum() / len(g)
        curve[name] = counts.tolist()
    # length curve
    lens = {"x": list(range(1, 366))}
    for name, mask in [("all", np.ones(len(ip), dtype=bool))] + [(t, types == k) for k, t in enumerate(TYPES)]:
        lm = L[mask & done]
        lens[name] = [float((lm >= x).mean()) for x in lens["x"]]
    return rows, curve, lens


RETURN = 30


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 5) if isinstance(v, float) else v) for k, v in r.items()})


def e2(table, types, last_day, w_end):
    P = prepare(table, w_end, last_day)
    tp = types[table["start"].astype(np.int32) <= w_end]
    rows = []
    for family, grid in (("A", GRID_A), ("B", GRID_B)):
        for D in DELAYS:
            for N in grid:
                r = simulate(P, family, N, D)
                for name, mask in [("all", np.ones(P.n, dtype=bool))] + [(t, tp == k) for k, t in enumerate(TYPES)]:
                    if name != "all" and D != BASE_D:
                        continue
                    s = summarise(P, r, mask)
                    rows.append({"family": family, "N": N, "D": D, "network_type": name, **s})
    return rows


def main():
    cfg, table, types, first, last_day, w_end = load(1)
    print(f"episodes {len(types):,}; window ends day {w_end}; data ends day {last_day}")
    rows, curve, lens = e1(table, types, last_day, w_end)
    write_csv(TABLES / "E1_profile.csv", rows)
    for r in rows:
        print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()})
    np.savez(TABLES / "_e1_curves.npz", **{f"ret_{k}": np.array(v) for k, v in curve.items()},
             **{f"len_{k}": np.array(v) for k, v in lens.items()})
    rows2 = e2(table, types, last_day, w_end)
    write_csv(TABLES / "E2_release_curves.csv", rows2)
    print("E2 rows", len(rows2))


if __name__ == "__main__":
    main()
