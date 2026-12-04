import numpy as np
import pytest

from realdata.release_rules import prepare, simulate, summarise


def table(*episodes):
    """episodes: (ip, start, end) in sorted order; idx is counted per address."""
    ips, starts, ends, idxs = [], [], [], []
    count = {}
    for ip, s, e in episodes:
        count[ip] = count.get(ip, 0) + 1
        ips.append(ip), starts.append(s), ends.append(e), idxs.append(count[ip])
    return {"ip": np.array(ips, dtype=np.uint32), "start": np.array(starts, dtype=np.uint16),
            "end": np.array(ends, dtype=np.uint16), "idx": np.array(idxs, dtype=np.uint16)}


# One address, abusive on days 0 to 4 and again on days 10 to 12. Window ends on day 100, data on day 200.
T = table((1, 0, 4), (1, 10, 12))


def run(family, N, D, t=T, end=100):
    P = prepare(t, end, 200)
    return P, simulate(P, family, N, D)


def test_quiet_days_rule_counts_by_hand():
    _, r = run("B", 3, 1)
    assert r["leaked"].tolist() == [1, 1]          # one detection day each time
    assert r["over"].tolist() == [3, 3]            # three quiet days blocked after each episode
    assert r["release"].tolist() == [True, True]
    assert r["reoffend"].tolist() == [True, False]  # first release was followed by the second episode


def test_quiet_days_rule_that_outlasts_the_gap_keeps_the_address_blocked():
    _, r = run("B", 10, 1)
    assert r["leaked"].tolist() == [1, 0]          # second episode starts while still blocked
    assert r["over"].tolist() == [5, 10]           # only the 5 quiet days between episodes, then 10 after
    assert r["release"].tolist() == [False, True]  # first block never ended before the address came back


def test_n_days_after_listing_leaks_when_abuse_outlasts_the_block():
    _, r = run("A", 3, 1)
    assert r["leaked"].tolist() == [2, 1]
    assert r["over"].tolist() == [0, 1]
    assert r["reoffend"].tolist() == [True, False]  # block ended on day 3, address still listed on day 4


def test_n_days_after_listing_renewed_by_a_return_before_it_expires():
    _, r = run("A", 10, 1)
    assert r["leaked"].tolist() == [1, 0]
    assert r["over"].tolist() == [5, 7]
    assert r["release"].tolist() == [False, True]


def test_slow_detection_misses_short_episodes_entirely():
    _, r = run("B", 3, 5)
    assert r["blocked"].tolist() == [False, False]
    assert r["leaked"].tolist() == [5, 3]           # whole episode leaks
    assert r["over"].tolist() == [0, 0]


def test_zero_detection_delay_and_zero_quiet_days_is_perfect():
    _, r = run("B", 0, 0)
    assert r["leaked"].sum() == 0 and r["over"].sum() == 0


def test_window_end_cuts_the_count():
    P, r = run("B", 50, 1, end=20)
    # second episode ends on day 12, block runs to day 62 but the window ends on day 20
    assert r["over"].tolist()[1] == 8


def test_episodes_after_the_window_are_dropped_but_still_count_as_the_next_return():
    t = table((1, 0, 4), (1, 30, 31))
    P = prepare(t, 10, 200)
    assert P.n == 1
    r = simulate(P, "B", 3, 1)
    assert r["reoffend"].tolist() == [True]          # next episode on day 30 is within 30 days of release on day 8


def test_summary_averages_and_reoffence_rate():
    P, r = run("B", 3, 1)
    s = summarise(P, r, np.ones(P.n, dtype=bool))
    assert s["episodes"] == 2
    assert s["leaked_per_episode"] == 1 and s["over_per_episode"] == 3
    assert s["reoffence_30d"] == pytest.approx(0.5)


def test_release_too_near_the_end_of_the_data_is_not_scored():
    P = prepare(T, 100, 14)      # data ends on day 14: no release can be judged
    r = simulate(P, "B", 3, 1)
    assert not r["valid"].any()


def test_unknown_family_is_refused():
    P = prepare(T, 100, 200)
    with pytest.raises(ValueError):
        simulate(P, "C", 3, 1)


def test_two_addresses_do_not_interfere():
    t = table((1, 0, 4), (2, 3, 6))
    P = prepare(t, 100, 200)
    r = simulate(P, "B", 2, 1)
    assert r["leaked"].tolist() == [1, 1] and r["over"].tolist() == [2, 2]
