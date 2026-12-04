"""Checks on the detection methods and the people matrices."""

import copy

import numpy as np
import pytest

from main_sim.config import load_config
from main_sim.detectors import attacker_abuse, build_units, false_flag_rates, method_list, people_matrices
from main_sim.world import generate

MIX = [0.45, 0.03, 0.34, 0.18]


def cfg_n(n=20000, multiplier=None):
    cfg = copy.deepcopy(load_config())
    cfg["world"]["n_addresses"] = n
    if multiplier is not None:
        cfg["detectors"]["shared_error_multiplier"] = multiplier
    return cfg


def chains():
    rs = np.array([0, 10], dtype=np.uint16)
    re_ = np.array([2, 12], dtype=np.uint16)
    return [(np.array([0]), np.array([2]), rs, re_) for _ in range(4)]


def method(cfg, name):
    return next(m for m in method_list(cfg) if m["name"] == name)


def test_the_method_list_and_the_slash24_switch():
    cfg = cfg_n()
    names = [m["name"] for m in method_list(cfg)]
    assert names == ["human", "crosscheck", "logistic", "huang_precise", "huang_sensitive"]
    cfg["detectors"]["slash24"]["simulate"] = True
    assert [m["name"] for m in method_list(cfg)][-3:] == ["slash24_N1", "slash24_N10", "slash24_N15"]


def test_attacker_abuse_matches_the_episodes():
    cfg = cfg_n(4000)
    w = generate(cfg, 1, chains(), MIX)
    ab = attacker_abuse(w)
    assert ab.sum() == int((w.ep_end.astype(int) - w.ep_start + 1).sum())
    row = np.searchsorted(w.attacker_addr, w.ep_addr[0])
    assert ab[row, w.ep_start[0]:w.ep_end[0] + 1].all()


def test_people_matrices_count_every_person_day():
    cfg = cfg_n(4000)
    w = generate(cfg, 2, chains(), MIX)
    K = 50
    unit = np.where(w.sp_addr < K, w.sp_addr, -1).astype(np.int32)
    pw, arr = people_matrices(w, unit, K)
    m = unit >= 0
    assert pw.sum() == int((w.sp_weight[m].astype(np.int64) * (w.sp_to[m].astype(np.int64) - w.sp_from[m] + 1)).sum())
    assert arr.sum() == int(w.sp_weight[m].astype(np.int64).sum())


@pytest.mark.parametrize("name", ["human", "crosscheck", "logistic", "huang_precise", "huang_sensitive"])
def test_caught_share_and_delay_follow_the_method(name):
    cfg = cfg_n()
    w = generate(cfg, 3, chains(), MIX)
    m = method(cfg, name)
    U = build_units(w, m, cfg, 3, attacker_abuse(w))
    A = len(w.attacker_addr)
    caught = U.caught[:A]
    assert abs(caught.mean() - m["recall"]) < 0.04
    delay = U.first_flag[:A][caught] - w.attacker_from[caught].astype(int)
    assert abs(delay.mean() - (m["delay"] + 0.5)) < 0.12 * m["delay"]
    assert (U.first_flag[:A][~caught] == -1).all()
    assert (delay >= 1).all()


def test_false_flags_follow_precision_and_the_shared_rate():
    cfg = cfg_n(60000)
    w = generate(cfg, 4, chains(), MIX)
    ab = attacker_abuse(w)
    A = len(w.attacker_addr)
    # human: precision 0.90 -> false flags = caught x 0.1 / 0.9
    m = method(cfg, "human")
    U = build_units(w, m, cfg, 4, ab)
    caught = int(U.caught[:A].sum())
    false = U.K - A
    assert false == pytest.approx(caught / 9, rel=0.3)
    # cross-check: 2% on ordinary addresses, 11.8% on shared ones
    m = method(cfg, "crosscheck")
    U = build_units(w, m, cfg, 4, ab)
    n_shared_inn = int((w.shared & ~w.is_attacker).sum())
    n_ord_inn = int((~w.shared & ~w.is_attacker).sum())
    expected = 0.02 * n_ord_inn + 0.118 * n_shared_inn
    assert (U.K - A) == pytest.approx(expected, rel=0.12)


def test_shared_error_multiplier_scales_the_shared_rate_only():
    assert false_flag_rates({"fpr": 0.02, "fpr_shared": 0.118}, 0.1, 1.0) == (0.02, 0.118)
    assert false_flag_rates({"fpr": 0.02, "fpr_shared": 0.118}, 0.1, 2.0) == (0.02, 0.236)
    o, s = false_flag_rates({"recall": 0.25, "precision": 0.9, "fpr_shared": None}, 0.1, 0.5)
    assert o == pytest.approx(0.25 * 0.1 * (0.1 / 0.9) / 0.9) and s == pytest.approx(0.5 * o)


def test_same_seed_and_method_give_the_same_units_and_methods_differ():
    cfg = cfg_n(8000)
    w = generate(cfg, 5, chains(), MIX)
    ab = attacker_abuse(w)
    a = build_units(w, method(cfg, "crosscheck"), cfg, 5, ab)
    b = build_units(w, method(cfg, "crosscheck"), cfg, 5, ab)
    c = build_units(w, method(cfg, "logistic"), cfg, 5, ab)
    assert (a.caught == b.caught).all() and (a.first_flag == b.first_flag).all() and a.K == b.K
    assert not (a.K == c.K and (a.caught == c.caught).all())


def test_false_flags_land_on_innocent_addresses_with_no_abuse():
    cfg = cfg_n(8000)
    w = generate(cfg, 6, chains(), MIX)
    U = build_units(w, method(cfg, "crosscheck"), cfg, 6, attacker_abuse(w))
    A = len(w.attacker_addr)
    assert not U.abuse[A:].any() and not U.redetect_ok[A:].any() and U.caught[A:].all()
    assert (U.first_flag[A:] >= 0).all() and (U.first_flag[A:] < w.days).all()
    assert (U.n_innocent_addr[A:] == 1).all() and (U.n_innocent_addr[:A] == 0).all()


def test_block_units_signal_is_the_count_of_listed_addresses_in_the_block():
    cfg = cfg_n(4000)
    w = generate(cfg, 7, chains(), MIX)
    ab = attacker_abuse(w)
    blk = w.attacker_addr // 256
    for N in (1, 3):
        U = build_units(w, {"kind": "block", "N": N, "index": 9}, cfg, 7, ab)
        assert U.flagged0.all() and (U.type == -1).all()
        counts = np.zeros((int(blk.max()) + 1, w.days), dtype=int)
        for r, b in enumerate(blk):
            counts[b] += ab[r]
        want = (counts >= N)
        want = want[want.any(axis=1)]
        assert U.abuse.shape == want.shape and (U.abuse == want).all()
        assert U.n_innocent_addr.sum() == sum(
            min(256, 4000 - 256 * b) for b in np.nonzero((counts >= N).any(axis=1))[0]) - sum(
            int((blk == b).sum()) for b in np.nonzero((counts >= N).any(axis=1))[0])
