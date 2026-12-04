"""Integration: a small world through every method and policy; orderings that must hold."""

import copy

import numpy as np
import pytest

from main_sim.config import load_config
from main_sim.run import run_seed
from main_sim.world import generate
from realdata.adaptive import load_tables

MIX = [0.45, 0.03, 0.34, 0.18]


@pytest.fixture(scope="module")
def rows():
    cfg = copy.deepcopy(load_config())
    cfg["world"]["n_addresses"] = 20000
    rs = np.array([0, 10, 40], dtype=np.uint16)
    re_ = np.array([2, 12, 55], dtype=np.uint16)
    chains = [(np.array([0]), np.array([3]), rs, re_) for _ in range(4)]
    inputs = (chains, MIX, load_tables())
    return run_seed(cfg, 1, inputs)


def get(rows, method, policy, key):
    return next(r[key] for r in rows if r["method"] == method and r["policy"] == policy)


def test_every_method_and_policy_is_scored_and_the_world_is_the_same(rows):
    methods = {r["method"] for r in rows}
    policies = {r["policy"] for r in rows}
    assert len(methods) == 5 and len(policies) == 16 and len(rows) == 80
    assert len({r["innocent_users_total"] for r in rows}) == 1             # paired: one world
    assert len({r["attacker_abuse_days"] for r in rows}) == 1


def test_longer_fixed_expiry_blocks_more_innocent_days_and_catches_more_abuse(rows):
    for m in {r["method"] for r in rows}:
        days = [get(rows, m, f"fixed_{n}", "innocent_user_days_blocked") for n in (1, 10, 30, 90)]
        assert days == sorted(days), (m, days)
        caught = [get(rows, m, f"fixed_{n}", "attacker_abuse_days_caught") for n in (1, 10, 30, 90)]
        assert caught == sorted(caught), (m, caught)
        assert get(rows, m, "none", "innocent_user_days_blocked") >= days[-1]


def test_no_recovery_never_frees_anyone(rows):
    for m in {r["method"] for r in rows}:
        assert get(rows, m, "none", "freed_within_30d") == 0.0
        assert get(rows, m, "fixed_1", "freed_within_7d") > 0.5


def test_a_better_detector_does_not_change_the_attackers_it_cannot_see(rows):
    # the human baseline misses most attackers, so it leaves the most abuse unblocked under no recovery
    leaked = {m: get(rows, m, "none", "attacker_abuse_days_leaked") for m in {r["method"] for r in rows}}
    assert leaked["human"] == max(leaked.values())


def test_precision_follows_the_paper_for_human_and_logistic(rows):
    assert get(rows, "human", "none", "precision") == pytest.approx(0.90, abs=0.06)
    assert get(rows, "logistic", "none", "precision") == pytest.approx(0.974, abs=0.03)


def test_the_same_run_twice_gives_identical_numbers():
    cfg = copy.deepcopy(load_config())
    cfg["world"]["n_addresses"] = 5000
    rs = np.array([0, 10], dtype=np.uint16)
    re_ = np.array([2, 12], dtype=np.uint16)
    chains = [(np.array([0]), np.array([2]), rs, re_) for _ in range(4)]
    inputs = (chains, MIX, load_tables())
    a = run_seed(cfg, 2, inputs)
    b = run_seed(cfg, 2, inputs)
    assert a == b
