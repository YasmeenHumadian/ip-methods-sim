"""E8, simulation part: does the simulation reproduce the address reuse Ramanathan et al. 2020 saw on real blocklists?

They found reused addresses (legitimate users behind a blocked address) on 53 to 60% of 151 blocklists, with up to 78
legitimate users affected for up to 44 days. Those are statements about blocklists (a share of lists) and maxima
(up to), so we report the closest things our output has: for each method and a list-like policy, the share of blocked
attacker addresses that an innocent person was on while blocked, the largest number of innocent people on one such
address, and the longest time one innocent person was blocked. We do not claim a match; the table shows what we get.

Run:  python main_sim/check_reuse.py       Writes outputs/tables/E8_reuse_check.csv
"""
import csv
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from main_sim.config import load_config  # noqa: E402
from main_sim.detectors import attacker_abuse, build_units, method_list  # noqa: E402
from main_sim.recovery import policy_list, simulate_policy  # noqa: E402
from main_sim.run import load_inputs  # noqa: E402
from main_sim.world import generate  # noqa: E402

SEEDS = [1, 2, 3]
POLICIES = ["fixed_10", "fixed_30", "none"]


def reuse_stats(world, U, hist):
    K, T = U.K, U.T
    cum = np.zeros((K, T + 1), dtype=np.int16)
    cum[:, 1:] = np.cumsum(hist, axis=1)
    m = U.spell_unit >= 0
    su = U.spell_unit[m]
    f, t = world.sp_from[m].astype(np.int64), world.sp_to[m].astype(np.int64)
    days = (cum[su, t + 1] - cum[su, f]).astype(np.int64)
    own = U.n_innocent_addr[su] == 0                      # spells on attacker addresses
    blocked_att_units = np.nonzero((U.n_innocent_addr == 0) & hist.any(axis=1))[0]
    hit = (days > 0) & own
    reused_units = np.unique(su[hit])
    concurrent = (U.w * hist)[reused_units].max(axis=1) if len(reused_units) else np.array([0])
    return {
        "blocked_attacker_addresses": int(len(blocked_att_units)),
        "reused_share": float(len(reused_units) / max(len(blocked_att_units), 1)),
        "max_innocent_people_on_one_reused_address": int(concurrent.max()),
        "p99_innocent_people_on_a_reused_address": float(np.percentile(concurrent, 99)),
        "longest_block_for_one_innocent_person_days": int(days[hit].max()) if hit.any() else 0,
        "p99_days_blocked_for_an_affected_person": float(np.percentile(days[hit], 99)) if hit.any() else 0.0,
    }


def main():
    cfg = load_config()
    chains, mix, tables = load_inputs(cfg)
    methods = method_list(cfg)
    pols = [p for p in policy_list(cfg, tables) if p["name"] in POLICIES]
    rows = []
    for seed in SEEDS:
        w = generate(cfg, seed, chains, mix)
        ab = attacker_abuse(w)
        for m in methods:
            U = build_units(w, m, cfg, seed, ab)
            for pi, pol in enumerate(pols):
                h = simulate_policy(U, pol, np.random.default_rng([cfg["run"]["seed_base"], seed, 9000 + pi]),
                                    cfg["detectors"]["redetect_delay_days"])
                rows.append({"seed": seed, "method": m["name"], "policy": pol["name"], **reuse_stats(w, U, h)})
    path = ROOT / "outputs" / "tables" / "E8_reuse_check.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0]))
        wr.writeheader()
        wr.writerows(rows)
    import pandas as pd
    d = pd.DataFrame(rows).groupby(["method", "policy"], sort=False).agg(
        reused_share=("reused_share", "mean"), max_people=("max_innocent_people_on_one_reused_address", "max"),
        p99_people=("p99_innocent_people_on_a_reused_address", "mean"),
        longest_days=("longest_block_for_one_innocent_person_days", "max"),
        p99_days=("p99_days_blocked_for_an_affected_person", "mean"))
    print(d.round(3).to_string())


if __name__ == "__main__":
    main()
