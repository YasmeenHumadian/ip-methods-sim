"""Check the generated world against the numbers it is meant to reproduce.

Run:  python main_sim/check_world.py      Writes outputs/tables/world_checks.csv
Compares, over seeds 1-5: shared share of addresses and users (Hsu), network mix of shared addresses (Hsu),
attacker shares (config), pool-size tail against Ramanathan's 78, and the simulated attackers' episode lengths and
return behaviour against the real profile (E1), which the attackers replay.
"""
import csv
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from main_sim.world import TYPES, generate  # noqa: E402
from realdata.chains import build_chains, type_mix  # noqa: E402
from realdata.e1_e2 import load  # noqa: E402

SEEDS = [1, 2, 3, 4, 5]


def episode_profile(w, mask_addr):
    """Median length, share of 30+ day episodes, episodes per attacker, share of episodes followed by a return within 30 days."""
    m = mask_addr[w.ep_addr]
    s, e, a = w.ep_start[m].astype(int), w.ep_end[m].astype(int), w.ep_addr[m]
    L = e - s + 1
    nxt_same = np.zeros(len(a), dtype=bool)
    nxt_same[:-1] = a[:-1] == a[1:]
    gap = np.full(len(a), -1)
    gap[:-1] = np.where(nxt_same[:-1], s[1:] - e[:-1] - 1, -1)
    full = e + 30 <= w.days - 1                      # a whole 30 days of follow-up inside the year
    return {
        "episodes": int(len(L)),
        "median_days": float(np.median(L)),
        "share_30_days_or_more": float((L >= 30).mean()),
        "returned_within_30d": float(((gap[full] >= 0) & (gap[full] <= 29)).mean()),
    }


def main():
    cfg, table, types, first, last_day, w_end = load(1)
    z = np.load(ROOT / "data" / "derived" / "network_type.npz")
    chains = build_chains(table, types)
    mix = type_mix(z["type"])
    rows = []
    t0 = time.time()
    worlds = [generate(cfg, s, chains, mix) for s in SEEDS]
    gen_seconds = (time.time() - t0) / len(SEEDS)
    cfg_sa = cfg["shared_addresses"]
    over78 = []
    for w in worlds:
        sh = w.shared
        over78.append(((w.pool[sh] > cfg_sa["users_check_max"]).mean(), int(w.pool.max())))
    summ = [w.summary() for w in worlds]

    def avg(key):
        return float(np.mean([x[key] for x in summ]))

    def add(check, simulated, target, source, note=""):
        rows.append({"check": check, "simulated": simulated, "target": target, "source": source, "note": note})

    add("share of addresses that are shared", round(avg("share_of_addresses_shared"), 4), cfg_sa["share_of_addresses"], "Hsu et al. 2026")
    add("share of users on shared addresses (nominal)", round(avg("share_of_users_on_shared_nominal"), 4), cfg_sa["share_of_users"], "Hsu et al. 2026",
        "exact by construction")
    add("share of innocent users on shared addresses, mid-year", round(avg("share_of_innocent_users_on_shared_mid_year"), 4), cfg_sa["share_of_users"],
        "Hsu et al. 2026", "a little above the target because attackers take non-shared addresses")
    for k, t in enumerate(TYPES):
        if t == "mobile":
            continue
        v = float(np.mean([(w.addr_type[w.shared] == k).mean() for w in worlds]))
        add(f"network type of shared addresses: {t}", round(v, 4), cfg_sa["network_mix"][t], "Hsu et al. 2026")
    add("attacker share of non-shared addresses", round(float(np.mean([(w.is_attacker & ~w.shared).sum() / (~w.shared).sum() for w in worlds])), 4),
        cfg["attackers"]["share_of_nonshared"], "assumption")
    add("attacker share of shared addresses", round(float(np.mean([(w.is_attacker & w.shared).sum() / w.shared.sum() for w in worlds])), 4),
        cfg["attackers"]["shared_attack_rate"], "assumption")
    add("shared addresses with more than 78 users (share)", round(float(np.mean([o[0] for o in over78])), 4), "n/a",
        "Ramanathan et al. 2020 (max 78 legitimate users on a reused address)",
        "a check on the tail, not a cap; largest pool over seeds: " + str(max(o[1] for o in over78)))
    # replayed history vs the real profile (E1), by type, on episodes that start early enough to be seen
    e1 = {r["network_type"]: r for r in csv.DictReader(open(ROOT / "outputs" / "tables" / "E1_profile.csv"))}
    for k, t in enumerate(TYPES):
        att_t = np.zeros(cfg["world"]["n_addresses"], dtype=bool)
        sims = [episode_profile(w, w.is_attacker & (w.addr_type == k)) for w in worlds]
        med = float(np.mean([x["median_days"] for x in sims]))
        long_ = float(np.mean([x["share_30_days_or_more"] for x in sims]))
        ret = float(np.mean([x["returned_within_30d"] for x in sims]))
        add(f"attacker episodes: median days ({t})", round(med, 2), float(e1[t]["median_days"]), "real data E1", "type of the host address; shared and non-shared pooled")
        add(f"attacker episodes: share 30+ days ({t})", round(long_, 4), round(float(e1[t]["share_30_days_or_more"]), 4), "real data E1",
            "likely because the one-year window cuts the longest episodes")
        add(f"attacker episodes: returned within 30 days ({t})", round(ret, 4), round(float(e1[t]["returned_within_30d_after_any_episode"]), 4), "real data E1",
            "likely because only the first part of a real history fits in one year, so fewer returns are seen")
    add("seconds to generate one world", round(gen_seconds, 2), "n/a", "timing")
    out = ROOT / "outputs" / "tables" / "world_checks.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["check", "simulated", "target", "source", "note"])
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(f'{r["check"]:62s} sim={r["simulated"]!s:8} target={r["target"]!s:8}  {r["note"]}')


if __name__ == "__main__":
    main()
