"""Hand-worked checks of the recovery engine: each case follows one unit through the days and checks the blocked days."""

import numpy as np

from main_sim.detectors import Units
from main_sim.recovery import simulate_policy


def unit(T, abuse_days=(), first_flag=-1, caught=True, flagged0=False, redetect=True, typ=0, w=None, arr=None):
    ab = np.zeros((1, T), dtype=bool)
    for a, b in abuse_days:
        ab[0, a:b + 1] = True
    w = np.zeros((1, T), dtype=np.int32) if w is None else w
    arr = np.zeros((1, T), dtype=np.int32) if arr is None else arr
    return Units(K=1, T=T, abuse=ab, caught=np.array([caught]), first_flag=np.array([first_flag], dtype=np.int32),
                 flagged0=np.array([flagged0]), redetect_ok=np.array([redetect]), type=np.array([typ], dtype=np.int8),
                 w=w, arr=arr, n_innocent_addr=np.array([0], dtype=np.int32), att_unit=np.array([0], dtype=np.int32),
                 spell_unit=np.array([0], dtype=np.int32))


def blocked_days(U, policy, seed=0):
    h = simulate_policy(U, policy, np.random.default_rng(seed), redetect_delay=1)
    return np.nonzero(h[0])[0].tolist()


def span(a, b):
    return list(range(a, b + 1))


def test_none_blocks_from_the_flag_to_the_end_of_the_year():
    U = unit(30, [(5, 7)], first_flag=3)
    assert blocked_days(U, {"kind": "none"}) == span(3, 29)


def test_a_missed_attacker_is_never_blocked():
    U = unit(30, [(5, 7)], first_flag=-1, caught=False)
    assert blocked_days(U, {"kind": "none"}) == []
    assert blocked_days(U, {"kind": "fixed", "N": 5}) == []


def test_fixed_expiry_counts_from_listing_and_restarts_on_new_episode():
    # flagged on day 3; abuse starts on day 5 while blocked -> block restarts, ends after day 9
    # abuse again on 20-22: unblocked, so it leaks day 20 and is blocked again from day 21 (run longer than 1 day)
    U = unit(40, [(5, 7), (20, 22)], first_flag=3)
    assert blocked_days(U, {"kind": "fixed", "N": 5}) == span(3, 9) + span(21, 25)


def test_fixed_expiry_of_one_day_blocks_one_day_for_a_false_flag():
    U = unit(30, [], first_flag=4, redetect=False)
    assert blocked_days(U, {"kind": "fixed", "N": 1}) == [4]
    assert blocked_days(U, {"kind": "fixed", "N": 10}) == span(4, 13)


def test_decay_releases_on_the_tenth_quiet_day_for_half_life_three():
    U = unit(40, [(5, 7)], first_flag=6)
    # abuse ends on day 7; strength 0.5 ** (k / 3) first falls below 0.1 on quiet day k = 10, i.e. day 17
    assert blocked_days(U, {"kind": "decay", "H": 3, "below": 0.1}) == span(6, 16)
    # half-life 10: below 0.1 on quiet day 34, i.e. day 41
    U2 = unit(60, [(5, 7)], first_flag=6)
    assert blocked_days(U2, {"kind": "decay", "H": 10, "below": 0.1}) == span(6, 40)


def test_decay_is_reset_by_abuse():
    U = unit(60, [(5, 7), (12, 12)], first_flag=6)
    # abuse again on day 12 (while blocked): strength back to 1; quiet from day 13, released on day 12 + 10 = 22
    assert blocked_days(U, {"kind": "decay", "H": 3, "below": 0.1}) == span(6, 21)


def test_probation_released_after_base_quiet_days():
    U = unit(50, [(5, 7)], first_flag=6)
    pol = {"kind": "probation", "doubling": False, "base": 10, "window": 14}
    # last abuse day 7, released on day 7 + 10 + 1 = 18
    assert blocked_days(U, pol) == span(6, 17)


def test_probation_violation_reblocks_at_once_and_doubling_doubles_the_next_block():
    U = unit(60, [(5, 7), (25, 25)], first_flag=6)       # released day 18; probation days 18-31; abuse on day 25
    flat = blocked_days(U, {"kind": "probation", "doubling": False, "base": 10, "window": 14})
    # re-blocked on day 25 itself, released on day 25 + 10 + 1 = 36
    assert flat == span(6, 17) + span(25, 35)
    dbl = blocked_days(U, {"kind": "probation", "doubling": True, "base": 10, "window": 14})
    # the second block uses 20 quiet days: released on day 25 + 20 + 1 = 46
    assert dbl == span(6, 17) + span(25, 45)


def test_probation_clean_window_resets_the_quiet_days():
    # violation on day 25 doubles to 20 (released day 46); window 46-59 clean, then abuse on day 70 is NOT in probation:
    # it is re-detected after a day of abuse, and the block uses the base 10 again
    U = unit(100, [(5, 7), (25, 25), (70, 72)], first_flag=6)
    got = blocked_days(U, {"kind": "probation", "doubling": True, "base": 10, "window": 14})
    assert got == span(6, 17) + span(25, 45) + span(71, 82)    # last abuse day 72, released day 83; 20 quiet days would run to 92


def test_adaptive_uses_the_table_for_the_episode_that_just_ended():
    table = np.zeros((4, 4, 6), dtype=int)
    table[0, 0, 2] = 7                                   # network type 0, first episode, 3-4 days long
    U = unit(40, [(5, 7)], first_flag=6, typ=0)
    pol = {"kind": "adaptive", "table": table, "global_n": 3}
    # episode ends after day 7 (3 days: bucket 2) -> 7 quiet days -> released on day 7 + 7 + 1 = 15
    assert blocked_days(U, pol) == span(6, 14)


def test_adaptive_uses_the_global_n_for_a_flag_with_no_abuse_behind_it():
    table = np.full((4, 4, 6), 50)
    U = unit(30, [], first_flag=4, redetect=False, typ=0)
    assert blocked_days(U, {"kind": "adaptive", "table": table, "global_n": 3}) == span(4, 7)


def test_adaptive_counts_episodes_so_far():
    table = np.zeros((4, 4, 6), dtype=int)
    table[0, 0, :] = 2                                   # first episode: 2 quiet days
    table[0, 1, :] = 9                                   # second episode: 9 quiet days
    U = unit(60, [(5, 6), (20, 21)], first_flag=5, typ=0)
    got = blocked_days(U, {"kind": "adaptive", "table": table, "global_n": 3})
    # first block 5..(6+2)=8; second episode starts day 20 (unblocked, leaks 20), blocked from 21, ends 21, quiet 9 -> through 30
    assert got == span(5, 8) + span(21, 30)


def test_appeal_succeeds_only_when_the_address_was_quiet_for_five_days():
    T = 40
    w = np.ones((1, T), dtype=np.int32)
    arr = np.zeros((1, T), dtype=np.int32)
    arr[0, 12] = 1                                       # a new innocent person arrives on day 12
    U = unit(T, [(5, 7)], first_flag=6, w=w, arr=arr)
    pol = {"kind": "appeal", "rate": 1.0, "days": 5}
    # appeal filed on day 6, decided on day 11: abuse on day 7 is within the last five days -> refused.
    # the person arriving on day 12 appeals, decided on day 17: quiet since day 7 -> released on day 17
    assert blocked_days(U, pol) == span(6, 16)


def test_appeal_with_zero_rate_never_releases():
    T = 40
    w = np.ones((1, T), dtype=np.int32)
    U = unit(T, [(5, 7)], first_flag=6, w=w)
    assert blocked_days(U, {"kind": "appeal", "rate": 0.0, "days": 5}) == span(6, 39)


def test_block_units_flagged_from_the_start_are_blocked_by_abuse_after_a_day():
    # a /24-style unit: the signal is on days 10-12; blocked from day 11 (second day), fixed expiry 3 days from then
    U = unit(30, [(10, 12)], first_flag=-1, flagged0=True)
    assert blocked_days(U, {"kind": "fixed", "N": 3}) == span(11, 13)
