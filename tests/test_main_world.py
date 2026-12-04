"""Checks on the simulated world generator."""

import copy

import numpy as np
import pytest

from main_sim.config import load_config
from main_sim.world import change_events, exact_counts, generate, solve_pool_sizes

MIX = [0.45, 0.03, 0.34, 0.18]


def small_cfg(n=4000):
    cfg = copy.deepcopy(load_config())
    cfg["world"]["n_addresses"] = n
    return cfg


def fake_chains(eps=((0, 2), (10, 10), (40, 55))):
    """One real history for every network type: episodes given as (start, end) relative to the first."""
    rs = np.array([a for a, _ in eps], dtype=np.uint16)
    re_ = np.array([b for _, b in eps], dtype=np.uint16)
    return [(np.array([0]), np.array([len(eps)]), rs, re_) for _ in range(4)]


def test_exact_counts_sum_and_follow_shares():
    c = exact_counts(1600, [0.82, 0.0, 0.14, 0.04])
    assert c.sum() == 1600 and c.tolist() == [1312, 0, 224, 64]
    assert exact_counts(7, [1, 1, 1]).sum() == 7


def test_pool_sizes_sum_exactly_respect_minimum_and_have_a_heavy_tail():
    rng = np.random.default_rng(3)
    sizes = solve_pool_sizes(rng, 1600, 68660, 1.0, 2)
    assert sizes.sum() == 68660 and sizes.min() >= 2
    assert sizes.max() > 5 * np.median(sizes)
    light = solve_pool_sizes(np.random.default_rng(3), 1600, 68660, 0.6, 2)
    heavy = solve_pool_sizes(np.random.default_rng(3), 1600, 68660, 1.4, 2)
    assert light.max() < sizes.max() < heavy.max()


def test_counts_types_and_attackers_follow_the_config():
    cfg = small_cfg()
    w = generate(cfg, 1, fake_chains(), MIX)
    n_sh = int(round(0.016 * 4000))
    n_ns = 4000 - n_sh
    assert w.shared.sum() == n_sh
    sh_types = np.bincount(w.addr_type[w.shared], minlength=4)
    assert sh_types.tolist() == exact_counts(n_sh, [0.82, 0, 0.14, 0.04]).tolist()
    ns_types = np.bincount(w.addr_type[~w.shared], minlength=4)
    assert ns_types.tolist() == exact_counts(n_ns, MIX).tolist()
    assert w.pool.sum() == int(round(0.411 / 0.589 * n_ns))
    assert (w.pool[~w.shared] == 0).all() and (w.pool[w.shared] >= 2).all()
    assert (w.is_attacker & ~w.shared).sum() == int(round(0.10 * n_ns))
    assert (w.is_attacker & w.shared).sum() == int(round(0.02 * n_sh))
    assert len(w.attacker_addr) == w.is_attacker.sum()


def test_attackers_replay_the_real_history_they_were_given():
    cfg = small_cfg()
    w = generate(cfg, 2, fake_chains(), MIX)
    days = cfg["world"]["days"]
    for a, s0, last in zip(w.attacker_addr[:200], w.attacker_from[:200], w.attacker_to[:200]):
        m = w.ep_addr == a
        s, e = w.ep_start[m].astype(int), w.ep_end[m].astype(int)
        want = [(s0 + a_, min(s0 + b_, days - 1)) for a_, b_ in ((0, 2), (10, 10), (40, 55)) if s0 + a_ <= days - 1]
        assert list(zip(s, e)) == want
        assert last == e.max() and s[0] == s0


def test_episodes_are_sorted_inside_the_year_and_do_not_overlap():
    cfg = small_cfg()
    w = generate(cfg, 3, fake_chains(), MIX)
    assert w.ep_start.min() >= 0 and w.ep_end.max() <= cfg["world"]["days"] - 1
    assert (w.ep_start <= w.ep_end).all()
    same = w.ep_addr[1:] == w.ep_addr[:-1]
    assert (w.ep_addr[1:] >= w.ep_addr[:-1]).all()
    assert (w.ep_start[1:][same] > w.ep_end[:-1][same]).all()
    assert set(w.ep_addr.tolist()) == set(w.attacker_addr.tolist())


def test_user_spells_tile_the_year_around_each_attacker():
    cfg = small_cfg()
    days = cfg["world"]["days"]
    w = generate(cfg, 4, fake_chains(), MIX)
    order = np.lexsort((w.sp_from, w.sp_addr))
    assert (order == np.arange(len(order))).all()                  # already sorted
    length = (w.sp_to.astype(int) - w.sp_from + 1)
    assert (length >= 1).all()
    covered = np.bincount(w.sp_addr, weights=length, minlength=w.n)
    a0 = np.zeros(w.n, dtype=int)
    a1 = np.full(w.n, -1)
    a0[w.attacker_addr], a1[w.attacker_addr] = w.attacker_from, w.attacker_to
    ns = ~w.shared
    away = np.where(w.is_attacker, a1 - a0 + 1, 0)
    assert (covered[ns] == (days - away)[ns]).all()
    assert (covered[w.shared] == days).all()
    # no spell overlaps its neighbour on the same address, and none overlaps the attacker's stay
    same = w.sp_addr[1:] == w.sp_addr[:-1]
    assert (w.sp_from[1:][same] > w.sp_to[:-1][same]).all()
    att_sp = w.is_attacker[w.sp_addr] & ~w.shared[w.sp_addr]
    lo, hi = a0[w.sp_addr][att_sp], a1[w.sp_addr][att_sp]
    f, t = w.sp_from[att_sp].astype(int), w.sp_to[att_sp].astype(int)
    assert ((t < lo) | (f > hi)).all()
    # shared spells stand for the pool, minus the attacker if there is one
    sh = w.shared[w.sp_addr]
    assert (w.sp_weight[sh] == (w.pool - w.is_attacker.astype(int))[w.sp_addr[sh]]).all()
    assert (w.sp_weight[~sh] == 1).all()


def test_same_seed_same_world_different_seed_different_world():
    cfg = small_cfg()
    a, b, c = (generate(cfg, s, fake_chains(), MIX) for s in (5, 5, 6))
    assert (a.sp_from == b.sp_from).all() and (a.ep_start == b.ep_start).all() and (a.addr_type == b.addr_type).all()
    assert not (a.addr_type == c.addr_type).all()


@pytest.mark.parametrize("median", [1.0, 1.5, 100.0])
def test_reassignment_gap_follows_an_exponential_with_the_stated_median(median):
    """Gaps are whole days; the chance a gap is at most g days must be 1 - 0.5 ** (g / median), the exponential
    curve whose median is the stated one (so half the gaps are at most `median` days, up to the whole-day grid)."""
    rng = np.random.default_rng(11)
    days = 3000 if median > 50 else 400
    k = 1500 if median > 50 else 600
    ev_a, ev_d = change_events(rng, np.full(k, median), days)
    gaps = []
    for a in range(k):
        d = ev_d[ev_a == a]
        gaps.extend(np.diff(np.concatenate([[0], d])).tolist())
    gaps = np.array(gaps)
    for g in sorted({1, 2, 3, int(np.ceil(median)), int(2 * median)}):
        want = 1 - 0.5 ** (g / median)
        assert abs((gaps <= g).mean() - want) < 0.02, (median, g)
