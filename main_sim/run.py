"""Run methods x policies on one simulated world (one seed). Paired: every method and policy sees the same world,
and every policy sees the same detector output for a given method."""
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from main_sim.detectors import attacker_abuse, build_units, method_list  # noqa: E402
from main_sim.recovery import policy_list, simulate_policy  # noqa: E402
from main_sim.score import score  # noqa: E402
from main_sim.world import generate  # noqa: E402


def load_inputs(cfg):
    """Real-data inputs the world needs: attacker histories by type, type mix of non-shared addresses, adaptive tables."""
    from realdata.adaptive import load_tables
    from realdata.chains import build_chains, type_mix
    from realdata.e1_e2 import load
    _, table, types, *_ = load(1)
    z = np.load(ROOT / "data" / "derived" / "network_type.npz")
    return build_chains(table, types), type_mix(z["type"]), load_tables()


def run_seed(cfg, seed, inputs, methods=None, policies=None, world=None, verbose=False):
    chains, mix, tables = inputs
    world = world or generate(cfg, seed, chains, mix)
    att_abuse = attacker_abuse(world)
    methods = methods or method_list(cfg)
    policies = policies or policy_list(cfg, tables)
    redetect = cfg["detectors"]["redetect_delay_days"]
    rows = []
    for m in methods:
        U = build_units(world, m, cfg, seed, att_abuse)
        for pi, pol in enumerate(policies):
            rng = np.random.default_rng([cfg["run"]["seed_base"], seed, 5000 + m["index"], pi])
            hist = simulate_policy(U, pol, rng, redetect)
            s = score(world, U, hist, att_abuse)
            rows.append({"seed": seed, "method": m["name"], "policy": pol["name"], "units": U.K, **s})
        if verbose:
            print(f'  seed {seed} {m["name"]} done', flush=True)
    return rows


if __name__ == "__main__":
    from main_sim.config import load_config
    cfg = load_config()
    t = time.time()
    inputs = load_inputs(cfg)
    print("inputs", round(time.time() - t, 1), "s", flush=True)
    t = time.time()
    rows = run_seed(cfg, 1, inputs, verbose=True)
    print("one seed, all methods x policies:", round(time.time() - t, 1), "s;", len(rows), "settings")
    import csv
    with open("/tmp/smoke_seed1.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
