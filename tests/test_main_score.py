"""A hand-computed case for every metric in the scoring file."""

from types import SimpleNamespace

import numpy as np
import pytest

from main_sim.detectors import Units
from main_sim.score import score, weighted_median

T = 20


def make():
    # unit 0 = an attacker address, unit 1 = an innocent address wrongly flagged
    hist = np.zeros((2, T), dtype=bool)
    hist[0, 5:10] = True
    hist[0, 15:17] = True
    hist[1, 3:13] = True
    att_abuse = np.zeros((1, T), dtype=bool)
    att_abuse[0, 5:7] = True
    att_abuse[0, 15:18] = True
    #            unit  from  to  weight
    spells = [(0, 0, 4, 1),      # before any block
              (0, 8, 18, 1),     # blocked 8, 9, 15, 16: first block 8-9 ends while the person is there
              (1, 0, 19, 10),    # a shared address, 10 people: blocked 3-12, freed after 10 days
              (0, 15, 19, 1),    # blocked 15, 16, freed after 2 days
              (1, 11, 12, 1),    # blocked 11, 12 and leaves on day 12 while still blocked: not freed
              (-1, 0, 19, 5)]    # on an address that is never a unit
    su = np.array([s[0] for s in spells], dtype=np.int32)
    world = SimpleNamespace(
        sp_from=np.array([s[1] for s in spells], dtype=np.int16), sp_to=np.array([s[2] for s in spells], dtype=np.int16),
        sp_weight=np.array([s[3] for s in spells], dtype=np.int32), attacker_addr=np.array([0]),
        attacker_from=np.array([5], dtype=np.int16))
    U = Units(K=2, T=T, abuse=np.vstack([att_abuse, np.zeros((1, T), dtype=bool)]), caught=np.ones(2, dtype=bool),
              first_flag=np.zeros(2, dtype=np.int32), flagged0=np.zeros(2, dtype=bool), redetect_ok=np.ones(2, dtype=bool),
              type=np.zeros(2, dtype=np.int8), w=np.zeros((2, T), dtype=np.int32), arr=np.zeros((2, T), dtype=np.int32),
              n_innocent_addr=np.array([0, 1], dtype=np.int32), att_unit=np.array([0], dtype=np.int32), spell_unit=su)
    return world, U, hist, att_abuse


def test_every_metric_by_hand():
    world, U, hist, att_abuse = make()
    s = score(world, U, hist, att_abuse)
    assert s["innocent_user_days_blocked"] == 1 * 4 + 10 * 10 + 1 * 2 + 1 * 2
    assert s["innocent_users_affected"] == 1 + 10 + 1 + 1
    assert s["innocent_users_total"] == 1 + 1 + 10 + 1 + 1 + 5
    # unit 0 is an attacker's address (innocents blocked there: 4 + 2 days, 2 people); unit 1 a false flag (100 + 2 days, 11 people)
    assert s["innocent_user_days_from_attacker_addresses"] == 6 and s["innocent_user_days_from_false_flags"] == 102
    assert s["innocent_users_affected_by_attacker_addresses"] == 2 and s["innocent_users_affected_by_false_flags"] == 11
    assert s["median_days_per_affected"] == 10.0
    assert s["freed_within_1d"] == 0.0
    assert s["freed_within_7d"] == pytest.approx(2 / 13)       # the two people freed after 2 days
    assert s["freed_within_30d"] == pytest.approx(12 / 13)     # all but the one who left while blocked
    assert s["innocent_addresses_blocked"] == 1
    assert s["attacker_abuse_days"] == 5 and s["attacker_abuse_days_caught"] == 4 and s["attacker_abuse_days_leaked"] == 1
    assert s["attacker_blocked_days_without_abuse"] == 3
    assert s["attacker_addresses_blocked_share"] == 1.0
    assert s["delay_to_block_days"] == 0.0
    assert s["recall"] == 1.0 and s["precision"] == 0.5


def test_a_block_that_never_happens_scores_zero_harm():
    world, U, hist, att_abuse = make()
    s = score(world, U, np.zeros_like(hist), att_abuse)
    assert s["innocent_user_days_blocked"] == 0 and s["innocent_users_affected"] == 0
    assert s["attacker_abuse_days_leaked"] == 5 and s["attacker_addresses_blocked_share"] == 0.0
    assert np.isnan(s["median_days_per_affected"]) and np.isnan(s["delay_to_block_days"])


def test_weighted_median():
    assert weighted_median(np.array([2, 4, 10]), np.array([1, 1, 10])) == 10
    assert weighted_median(np.array([1, 2, 3]), np.array([1, 1, 1])) == 2
