"""E3: an adaptive release rule learned from the real lists, tested on days it never saw.

This policy is OUR OWN DESIGN, not taken from any of the 19 papers (the papers motivate it: P2 and the
reputation-recovery literature say blocks should lift sooner for addresses unlikely to return).

Rule (family B, "N quiet days"): when an abuse episode ends, look up N from a table keyed by
    network type (home ISP / mobile / cloud / other)
    x episodes so far at this address, capped at 4
    x length of the episode that just ended (1, 2, 3-4, 5-9, 10-19, 20+ days).
Everything in the key is known on the day the episode ends. N is the smallest number of quiet days for
which, in the TRAINING years, no more than `target` of released addresses were listed again within 30 days.
A key with too little training data falls back to a coarser key (type x episodes, then type, then all).

Training uses days up to `train_end` only: the later days are not used for the table, and a release whose
30-day follow-up would run past `train_end` is not counted.

Run:  python realdata/adaptive.py
Writes outputs/tables/E3_*.csv and outputs/figures/E3_adaptive_vs_fixed.png
"""

import csv
import datetime as dt
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from main_sim.config import load_config  # noqa: E402
from realdata.network_type import TYPES  # noqa: E402
from realdata.release_rules import prepare, simulate, summarise  # noqa: E402

TABLES = ROOT / "outputs" / "tables"
FIGS = ROOT / "outputs" / "figures"

K_MAX = 4
LEN_EDGES = [2, 3, 5, 10, 20]                      # buckets: 1 | 2 | 3-4 | 5-9 | 10-19 | 20+
LEN_LABELS = ["1", "2", "3-4", "5-9", "10-19", "20+"]
N_LEN = len(LEN_LABELS)
N_TYPES = len(TYPES)
MIN_RELEASES = 300                                  # least training releases before a key is trusted
N_GRID = (list(range(0, 31)) + list(range(32, 61, 2)) + list(range(65, 121, 5)) + list(range(130, 366, 15)) + [365])
N_CAP = 365


def length_bucket(L):
    return np.digitize(L, LEN_EDGES)


def cell_id(types, idx, L):
    k = np.minimum(idx, K_MAX) - 1
    return (types * K_MAX + k) * N_LEN + length_bucket(L)


def train_tallies(P, types, D):
    """For each N in N_GRID and each key: releases with a full follow-up, and how many came back."""
    n_cells = N_TYPES * K_MAX * N_LEN
    cell = cell_id(types, P.idx, P.e - P.s + 1)
    valid = np.zeros((len(N_GRID), n_cells), dtype=np.int64)
    back = np.zeros_like(valid)
    over = np.zeros((len(N_GRID), n_cells), dtype=np.float64)
    for i, N in enumerate(N_GRID):
        r = simulate(P, "B", N, D)
        v = r["valid"]
        valid[i] = np.bincount(cell[v], minlength=n_cells)
        back[i] = np.bincount(cell[v & r["reoffend"]], minlength=n_cells)
        over[i] = np.bincount(cell, weights=r["over"], minlength=n_cells)
    shape = (len(N_GRID), N_TYPES, K_MAX, N_LEN)
    return valid.reshape(shape), back.reshape(shape), over.reshape(shape)


def smallest_n(valid, back, target):
    """Per group: the smallest N in the grid whose training re-offence rate is at most target.

    valid, back have the grid on axis 0 and the group axes after it. NaN where the group is too small;
    N_CAP where no N in the grid reaches the target.
    """
    with np.errstate(invalid="ignore", divide="ignore"):
        rate = np.where(valid > 0, back / valid, np.nan)
    ok = rate <= target
    first = np.argmax(ok, axis=0)
    out = np.where(ok.any(axis=0), np.asarray(N_GRID)[first], N_CAP).astype(float)
    out[valid[0] < MIN_RELEASES] = np.nan                 # valid[0] is N = 0, the most releases a group can have
    return out


def _levels(*arrays):
    """Each array has the grid on axis 0 then (type, episodes, length). Aggregate to 4 levels of key."""
    return [
        list(arrays),
        [a.sum(axis=3) for a in arrays],
        [a.sum(axis=(2, 3)) for a in arrays],
        [a.sum(axis=(1, 2, 3)) for a in arrays],
    ]


def _compose(tabs):
    """Finest key with enough data wins. Returns N per key and the level that supplied it."""
    shape = (N_TYPES, K_MAX, N_LEN)
    N = np.full(shape, np.nan)
    lev = np.full(shape, -1)
    full = [
        tabs[0],
        np.broadcast_to(tabs[1][:, :, None], shape),
        np.broadcast_to(tabs[2][:, None, None], shape),
        np.broadcast_to(np.asarray(tabs[3]), shape),
    ]
    for j in range(3, -1, -1):                              # finest level last, so it wins where it exists
        use = ~np.isnan(full[j])
        N[use] = full[j][use]
        lev[use] = j
    if np.isnan(N).any():
        raise ValueError("too little training data for even the all-addresses level")
    return N.astype(np.int32), lev


def build_table(valid, back, target):
    """Variant 1, "each key meets the target": N is the smallest for which that key's training re-offence
    rate is at most target. Returns the table, the level used per key, and the all-addresses N."""
    tabs = [smallest_n(v, b, target) for v, b in _levels(valid, back)]
    N, lev = _compose(tabs)
    return N, lev, float(tabs[3])


def _cost_table(levels, lam, target):
    """For one lambda: per group, the N minimising over-blocked days + lam * (returns - target * releases)."""
    tabs = []
    for v, b, o in levels:
        cost = o + lam * (b - target * v)
        i = np.argmin(cost, axis=0)
        out = np.asarray(N_GRID, dtype=float)[i]
        out = np.where(v[0] < MIN_RELEASES, np.nan, out)
        tabs.append(out)
    return tabs


def build_table_cost_balanced(valid, back, over, target):
    """Variant 2, "balance the cost": every key gets the N that minimises total over-blocked days, subject to
    the all-addresses training re-offence rate being the target. A multiplier lam (days of blocking one
    avoided return is worth) is found by bisection on the training data. Equalising the rate across keys
    (variant 1) is not the cheapest way to hit an overall rate; this is."""
    levels = _levels(valid, back, over)

    def predicted_rate(lam):
        tabs = _cost_table(levels, lam, target)
        N, _ = _compose(tabs)
        gi = np.searchsorted(N_GRID, N)
        idx = np.indices(N.shape)
        v = valid[gi, idx[0], idx[1], idx[2]].sum()
        b = back[gi, idx[0], idx[1], idx[2]].sum()
        return b / v, N

    lo, hi = 1e-3, 1e8                                       # rate falls as lam rises
    rate_hi, _ = predicted_rate(hi)
    if rate_hi > target:                                      # the grid cannot reach the target: take the largest N
        lam = hi
    else:
        for _ in range(60):
            mid = np.sqrt(lo * hi)
            if predicted_rate(mid)[0] > target:
                lo = mid
            else:
                hi = mid
        lam = hi
    rate, N = predicted_rate(lam)
    _, lev = _compose(_cost_table(levels, lam, target))
    return N, lev, float(rate), float(lam)


def deploy(P, types, table):
    """The table's N for every episode of P."""
    k = np.minimum(P.idx, K_MAX) - 1
    return table[types, k, length_bucket(P.e - P.s + 1)]


def day_index(first, day):
    return (day - first).days


def run_split(label, table_ep, types_all, first, last_day, train_end, test_start, test_end, targets, D):
    tr_end = day_index(first, train_end)
    te_start = day_index(first, test_start)
    te_end = day_index(first, test_end)
    s_all = table_ep["start"].astype(np.int32)
    P_tr = prepare(table_ep, tr_end, tr_end)
    t_tr = types_all[s_all <= tr_end]
    valid, back, over = train_tallies(P_tr, t_tr, D)
    P = prepare(table_ep, te_end, last_day)
    t_te = types_all[s_all <= te_end]
    test = P.s >= te_start
    masks = [("all", test)] + [(t, test & (t_te == k)) for k, t in enumerate(TYPES)]
    # fixed family-B curve on the test episodes (for the figure and for matching)
    fixed = []
    for N in N_GRID:
        r = simulate(P, "B", N, D)
        fixed.append((N, summarise(P, r, test)))
    rows, cells = [], []
    for target in targets:
        tab1, lev1, n_global = build_table(valid, back, target)
        tab2, lev2, train_rate2, lam = build_table_cost_balanced(valid, back, over, target)
        results = {}
        for policy, tab in (("adaptive_each_key", tab1), ("adaptive_cost_balanced", tab2)):
            r = simulate(P, "B", deploy(P, t_te, tab), D)
            results[policy] = r
            for name, m in masks:
                rows.append({"split": label, "D": D, "target": target, "policy": policy, "N": "", "network_type": name,
                             **summarise(P, r, m)})
        # fixed rule chosen from the training years only: the all-addresses N for this target
        r_f = simulate(P, "B", int(n_global), D)
        for name, m in masks:
            rows.append({"split": label, "D": D, "target": target, "policy": "fixed_from_training", "N": int(n_global),
                         "network_type": name, **summarise(P, r_f, m)})
        # fixed rule matched on the test years to each adaptive re-offence rate (it looks at the test, so it is a
        # ceiling for what a fixed rule can do)
        for policy in ("adaptive_each_key", "adaptive_cost_balanced"):
            ad = summarise(P, results[policy], test)["reoffence_30d"]
            match = next(((N, s_) for N, s_ in fixed if s_["reoffence_30d"] <= ad), fixed[-1])
            r_m = simulate(P, "B", match[0], D)
            for name, m in masks:
                rows.append({"split": label, "D": D, "target": target, "policy": f"fixed_matched_to_{policy}",
                             "N": match[0], "network_type": name, **summarise(P, r_m, m)})
        for policy, tab, lev in (("adaptive_each_key", tab1, lev1), ("adaptive_cost_balanced", tab2, lev2)):
            for k in range(N_TYPES):
                for e in range(K_MAX):
                    for b in range(N_LEN):
                        cells.append({"split": label, "D": D, "target": target, "policy": policy,
                                      "network_type": TYPES[k],
                                      "episodes_so_far": (str(e + 1) if e + 1 < K_MAX else f"{K_MAX}+"),
                                      "length_days": LEN_LABELS[b], "N_quiet_days": int(tab[k, e, b]),
                                      "key_level": int(lev[k, e, b]),
                                      "training_releases_at_N0": int(valid[0, k, e, b])})
    curve = [{"split": label, "D": D, "N": N, **s} for N, s in fixed]
    return rows, cells, curve


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    keys = []
    for r in rows:
        for k in r:
            if k not in keys:
                keys.append(k)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 5) if isinstance(v, float) else v) for k, v in r.items()})


def main():
    from realdata.e1_e2 import load
    cfg, table_ep, types, first, last_day, _ = load(1)
    rd = cfg["real_data"]
    targets = cfg["recovery"]["adaptive"]["reoffence_targets"]
    splits = [("main", rd["train_end"], rd["test_start"], rd["test_end"]),
              ("earlier_year", rd["second_split"]["train_end"], rd["second_split"]["test_start"], rd["second_split"]["test_end"])]
    all_rows, all_cells, all_curve = [], [], []
    for D in (1, 7):
        for label, tre, tes, tee in splits:
            rows, cells, curve = run_split(label, table_ep, types, first, last_day, tre, tes, tee, targets, D)
            all_rows += rows
            all_cells += cells
            all_curve += curve
            print(label, "D", D, "done", flush=True)
    write_csv(TABLES / "E3_adaptive_vs_fixed.csv", all_rows)
    write_csv(TABLES / "E3_adaptive_table.csv", all_cells)
    write_csv(TABLES / "E3_fixed_curve_on_test.csv", all_curve)
    for r in all_rows:
        if r["network_type"] == "all" and r["D"] == 1:
            print(f'{r["split"]:12s} {r["target"]:<5} {r["policy"]:36s} N={str(r["N"]):4s} over={r["over_per_episode"]:6.2f} '
                  f'leak={r["leaked_per_episode"]:.3f} back={r["reoffence_30d"]:.4f}')


if __name__ == "__main__" and not (len(sys.argv) > 1 and sys.argv[1] == "learn"):
    main()


def learn_tables(path=None):
    """Learn the cost-balanced adaptive table (main split, detection delay 1) for each target and save it for the
    simulation. Also saves the all-addresses N, which the simulation uses where the key is undefined (a block
    with no abuse yet, or a whole /24)."""
    from realdata.e1_e2 import load
    cfg, table_ep, types, first, last_day, _ = load(1)
    rd = cfg["real_data"]
    targets = cfg["recovery"]["adaptive"]["reoffence_targets"]
    tr_end = day_index(first, rd["train_end"])
    s_all = table_ep["start"].astype(np.int32)
    P_tr = prepare(table_ep, tr_end, tr_end)
    valid, back, over = train_tallies(P_tr, types[s_all <= tr_end], 1)
    tabs, glob, rates = [], [], []
    for target in targets:
        tab, _lev, rate, _lam = build_table_cost_balanced(valid, back, over, target)
        tabs.append(tab)
        glob.append(build_table(valid, back, target)[2])
        rates.append(rate)
    path = Path(path or ROOT / "data" / "derived" / "adaptive_tables.npz")
    np.savez(path, targets=np.array(targets), tables=np.array(tabs), global_n=np.array(glob),
             training_rate=np.array(rates), train_end=str(rd["train_end"]))
    return path


def load_tables(path=None):
    z = np.load(Path(path or ROOT / "data" / "derived" / "adaptive_tables.npz"))
    return {"targets": z["targets"], "tables": z["tables"], "global_n": z["global_n"].astype(int)}


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "learn":
    print("saved", learn_tables())
