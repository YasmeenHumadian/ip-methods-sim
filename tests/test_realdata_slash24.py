"""Hand-worked checks for the /24 measurements (E4)."""

import numpy as np

from realdata.slash24 import blocked_days, block_events, count_at, listed_address_days, run


def ip(a, b, c, d):
    return (a << 24) | (b << 16) | (c << 8) | d


def make(rows):
    """rows: (ip, start, end, idx)"""
    ips, s, e, i = zip(*rows)
    return {"ip": np.array(ips, dtype=np.uint32), "start": np.array(s, dtype=np.uint16),
            "end": np.array(e, dtype=np.uint16), "idx": np.array(i, dtype=np.uint16)}


# /24 A = 10.0.0.x : address .1 listed days 5-9, address .2 listed days 7-12, address .1 again days 20-21
# /24 B = 10.0.1.x : address .9 listed days 8-8
T = make([
    (ip(10, 0, 0, 1), 5, 9, 1),
    (ip(10, 0, 0, 2), 7, 12, 1),
    (ip(10, 0, 0, 1), 20, 21, 2),
    (ip(10, 0, 1, 9), 8, 8, 1),
])
A = ip(10, 0, 0, 0) >> 8
B = ip(10, 0, 1, 0) >> 8


def test_count_of_listed_addresses_by_day():
    keys, count = block_events(T)
    days = np.array([4, 5, 6, 7, 9, 10, 12, 13, 19, 20, 21, 22])
    got = count_at(keys, count, np.full(len(days), A), days)
    assert got.tolist() == [0, 1, 1, 2, 2, 1, 1, 0, 0, 1, 1, 0]
    assert count_at(keys, count, np.array([B, B, B]), np.array([7, 8, 9])).tolist() == [0, 1, 0]


def test_blocked_days_for_each_threshold():
    keys, count = block_events(T)
    # N=1: A blocked days 5-12 (8 days) and 20-21 (2 days); B day 8 -> 11 /24-days
    assert blocked_days(keys, count, 1, 0, 100) == 11
    # N=2: A has two listed on days 7-9 -> 3 days
    assert blocked_days(keys, count, 2, 0, 100) == 3
    # window cut: days 6-8 only, N=1 -> A 6,7,8 + B 8 = 4
    assert blocked_days(keys, count, 1, 6, 8) == 4


def test_listed_address_days():
    assert listed_address_days(T, 0, 100) == 5 + 6 + 2 + 1
    assert listed_address_days(T, 8, 9) == 2 + 2 + 1


def test_new_listing_shares():
    rows = run(T, {"w": (0, 100)}, [1, 2])
    r1, r2 = rows
    # new addresses = first episodes: (.1 day 5), (.2 day 7), (.9 day 8)
    assert r1["new_addresses"] == 3
    # day before listing: .1 day 4 -> A count 0 (not blocked); .2 day 6 -> A count 1 (blocked at N=1); .9 day 7 -> B count 0
    assert r1["new_addresses_whose_24_was_already_blocked"] == 1 / 3
    assert r2["new_addresses_whose_24_was_already_blocked"] == 0.0
    # never-listed-before /24s: .1 (first in A) and .9 (first in B) yes; .2 comes after .1 -> no
    assert r1["new_addresses_from_24s_never_listed_before"] == 2 / 3
    assert r1["space_ratio_blocked_to_listed"] == 11 * 256 / 14
