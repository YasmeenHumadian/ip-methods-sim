"""E5 to E7: the full grids, with a checkpoint file per seed so a lost workspace loses at most one seed.

  python main_sim/experiments.py main      20 seeds x 5 methods x 16 policies           -> runs_main/main/seed_XX.csv
  python main_sim/experiments.py sens      one change at a time (config sensitivity)     -> runs_main/sens_<name>/seed_XX.csv
Rerunning skips seeds that are already saved.
"""
import copy
import csv
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from main_sim.config import load_config  # noqa: E402
from main_sim.detectors import method_list  # noqa: E402
from main_sim.recovery import policy_list  # noqa: E402
from main_sim.run import load_inputs, run_seed  # noqa: E402

OUT = ROOT / "runs_main"


def shared_share_variant(cfg, share):
    """Change the share of addresses that are shared, keeping the average users per shared address at its base value
    (so the share of users moves with it)."""
    n = cfg["world"]["n_addresses"]
    sa = cfg["shared_addresses"]
    n_sh0 = round(sa["share_of_addresses"] * n)
    n_ns0 = n - n_sh0
    mean_pool = sa["share_of_users"] / (1 - sa["share_of_users"]) * n_ns0 / n_sh0
    n_sh = round(share * n)
    pool = mean_pool * n_sh
    sa["share_of_addresses"] = share
    sa["share_of_users"] = pool / (pool + (n - n_sh))


def variants(cfg):
    """(name, modified config) for each one-at-a-time change in config.sensitivity, in a fixed order."""
    sens = cfg["sensitivity"]
    out = []
    for v in sens["shared_share"]:
        c = copy.deepcopy(cfg)
        shared_share_variant(c, v)
        out.append((f"shared_share_{v}", c))
    for key, path in (("attacker_share", ("attackers", "share_of_nonshared")),
                      ("shared_attack_rate", ("attackers", "shared_attack_rate")),
                      ("fixed_line_median_days", ("reassignment", "fixed_line_median_days")),
                      ("shared_error_multiplier", ("detectors", "shared_error_multiplier")),
                      ("users_sigma", ("shared_addresses", "users_sigma")),
                      ("redetect_delay_days", ("detectors", "redetect_delay_days"))):
        for v in sens[key]:
            c = copy.deepcopy(cfg)
            c[path[0]][path[1]] = v
            out.append((f"{key}_{v}", c))
    return out


def run_grid(cfg, seeds, inputs, out_dir, policy_names=None):
    out_dir.mkdir(parents=True, exist_ok=True)
    methods = method_list(cfg)
    policies = policy_list(cfg, inputs[2])
    if policy_names:
        policies = [p for p in policies if p["name"] in policy_names]
    for s in seeds:
        path = out_dir / f"seed_{s:02d}.csv"
        if path.exists():
            continue
        t = time.time()
        rows = run_seed(cfg, s, inputs, methods=methods, policies=policies)
        tmp = path.with_suffix(".tmp")
        with open(tmp, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        tmp.rename(path)
        print(f"{out_dir.name} seed {s} {time.time() - t:.1f}s", flush=True)


def main(which, only=None):
    cfg = load_config()
    inputs = load_inputs(cfg)
    seeds = list(range(1, cfg["run"]["n_seeds"] + 1))
    if which == "main":
        run_grid(cfg, seeds, inputs, OUT / "main")
    elif which == "sens":
        s_seeds = list(range(1, cfg["sensitivity"]["seeds"] + 1))
        for name, c in variants(cfg):
            if only and only not in name:
                continue
            run_grid(c, s_seeds, inputs, OUT / f"sens_{name}", cfg["sensitivity"]["policies"])
    else:
        raise SystemExit("usage: experiments.py main | sens [part of a variant name]")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
