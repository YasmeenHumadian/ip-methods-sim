"""Tests for the adaptive release policy (E3)."""

import numpy as np
import pytest

from realdata import adaptive as ad
from realdata.release_rules import prepare


def test_length_buckets():
    got = ad.length_bucket(np.array([1, 2, 3, 4, 5, 9, 10, 19, 20, 400]))
    assert got.tolist() == [0, 1, 2, 2, 3, 3, 4, 4, 5, 5]


def test_cell_id_is_unique_per_key_and_caps_episode_count():
    seen = set()
    for t in range(ad.N_TYPES):
        for k in range(1, 5):
            for L in (1, 2, 3, 5, 10, 20):
                seen.add(int(ad.cell_id(np.array([t]), np.array([k]), np.array([L]))[0]))
    assert len(seen) == ad.N_TYPES * ad.K_MAX * ad.N_LEN
    same = ad.cell_id(np.array([0, 0]), np.array([4, 9]), np.array([5, 5]))
    assert same[0] == same[1]                                   # 4th and 9th episode share a key


def _toy_tallies(rate_by_n, releases=1000):
    """Tallies where every key has the same re-offence rate at each N."""
    shape = (len(ad.N_GRID), ad.N_TYPES, ad.K_MAX, ad.N_LEN)
    valid = np.full(shape, releases, dtype=np.int64)
    back = np.zeros(shape, dtype=np.int64)
    for i, n in enumerate(ad.N_GRID):
        back[i] = int(round(rate_by_n(n) * releases))
    over = np.zeros(shape)
    for i, n in enumerate(ad.N_GRID):
        over[i] = n * releases
    return valid, back, over


def test_smallest_n_picks_first_n_meeting_target():
    valid, back, _ = _toy_tallies(lambda n: max(0.0, 0.5 - 0.01 * n))
    N, lev, n_global = ad.build_table(valid, back, 0.10)
    # rate at N = 40 is exactly 0.10 and N = 40 is in the grid
    assert n_global == 40
    assert (N == 40).all() and (lev == 0).all()


def test_target_never_reached_gives_the_cap():
    valid, back, _ = _toy_tallies(lambda n: 0.9)
    N, _, n_global = ad.build_table(valid, back, 0.05)
    assert (N == ad.N_CAP).all() and n_global == ad.N_CAP


def test_small_key_falls_back_to_a_coarser_one():
    valid, back, _ = _toy_tallies(lambda n: max(0.0, 0.5 - 0.01 * n))
    valid[:, 0, 0, 0] = 10                                       # one key too small to trust
    back[:, 0, 0, 0] = 5
    N, lev, _ = ad.build_table(valid, back, 0.10)
    # took the (type, episodes) answer: pooled with the small key's 10 releases, so within a step or two of 40
    assert lev[0, 0, 0] == 1 and 40 <= N[0, 0, 0] <= 42
    assert lev[1, 1, 1] == 0


def test_cost_balanced_hits_the_target_and_does_not_cost_more_than_equal_rates():
    # two kinds of key: easy ones come back rarely, hard ones often
    shape = (len(ad.N_GRID), ad.N_TYPES, ad.K_MAX, ad.N_LEN)
    valid = np.full(shape, 2000, dtype=np.int64)
    back = np.zeros(shape, dtype=np.int64)
    over = np.zeros(shape)
    for i, n in enumerate(ad.N_GRID):
        easy = 0.30 * np.exp(-n / 5)
        hard = 0.70 * np.exp(-n / 30)
        rates = np.full(shape[1:], easy)
        rates[:, 2:, :] = hard
        back[i] = np.round(rates * 2000).astype(np.int64)
        over[i] = n * 2000
    target = 0.10
    N1, _, _ = ad.build_table(valid, back, target)
    N2, _, rate2, lam = ad.build_table_cost_balanced(valid, back, over, target)
    assert rate2 <= target + 1e-9 and lam > 0

    def totals(N):
        gi = np.searchsorted(ad.N_GRID, N)
        ix = np.indices(N.shape)
        return (over[gi, ix[0], ix[1], ix[2]].sum(),
                back[gi, ix[0], ix[1], ix[2]].sum() / valid[gi, ix[0], ix[1], ix[2]].sum())

    over1, rate1 = totals(N1)
    over2, rate_chk = totals(N2)
    assert rate_chk == pytest.approx(rate2)
    # cost-balanced meets the overall target with no more blocking than giving every key the same rate
    assert over2 <= over1 + 1e-9


def _random_table(rng, last, n_addresses=300):
    ips, starts, ends, idxs = [], [], [], []
    for ip in range(1, n_addresses + 1):
        t = int(rng.integers(0, 60))
        for k in range(1, 8):
            length = int(rng.integers(1, 12))
            s, e = t, t + length - 1
            if e > last - 3:
                break
            ips.append(ip), starts.append(s), ends.append(e), idxs.append(k)
            t = e + 1 + int(rng.integers(2, 45))
    return {"ip": np.array(ips, dtype=np.uint32), "start": np.array(starts, dtype=np.uint16),
            "end": np.array(ends, dtype=np.uint16), "idx": np.array(idxs, dtype=np.uint16)}


def test_training_table_does_not_depend_on_days_after_train_end():
    """Change everything that happens after train_end: the learned table must not move."""
    rng = np.random.default_rng(7)
    train_end, last = 200, 400
    table = _random_table(rng, last)
    types = rng.integers(0, ad.N_TYPES, size=len(table["ip"]))

    def learn(tbl, typ):
        s = tbl["start"].astype(np.int32)
        P = prepare(tbl, train_end, train_end)
        v, b, o = ad.train_tallies(P, typ[s <= train_end], 1)
        return v, b, o

    v1, b1, o1 = learn(table, types)
    # build a second world: same history up to train_end, different future for every address
    keep = table["start"] <= train_end
    altered = {k: v.copy() for k, v in table.items()}
    ends = altered["end"].astype(np.int32)
    # shift every episode that starts after train_end by 17 days, and drop every other one of them
    after = ~keep
    altered["start"] = np.where(after, altered["start"] + 17, altered["start"]).astype(np.uint16)
    altered["end"] = np.where(after, altered["end"] + 17, altered["end"]).astype(np.uint16)
    drop = after & (np.arange(len(ends)) % 2 == 0)
    altered = {k: v[~drop] for k, v in altered.items()}
    types2 = types[~drop]
    v2, b2, o2 = learn(altered, types2)
    assert (v1 == v2).all() and (b1 == b2).all() and np.allclose(o1, o2)


def test_deploy_uses_the_key_of_each_episode():
    table = np.arange(ad.N_TYPES * ad.K_MAX * ad.N_LEN, dtype=np.int32).reshape(ad.N_TYPES, ad.K_MAX, ad.N_LEN)

    class P:
        idx = np.array([1, 5])
        s = np.array([0, 10])
        e = np.array([0, 29])        # lengths 1 and 20

    out = ad.deploy(P, np.array([2, 3]), table)
    assert out.tolist() == [table[2, 0, 0], table[3, 3, 5]]
