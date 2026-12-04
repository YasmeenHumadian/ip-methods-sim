"""Check the vectorised release rules against a slow day-by-day simulation on random episodes."""

import numpy as np
import pytest

from realdata.release_rules import RETURN_WINDOW, prepare, simulate

END, LAST = 100, 150


def random_table(rng, n_addresses=40):
    ips, starts, ends, idxs = [], [], [], []
    for ip in range(1, n_addresses + 1):
        t = int(rng.integers(0, 40))
        for k in range(1, int(rng.integers(1, 7)) + 1):
            length = int(rng.integers(1, 16))
            s, e = t, t + length - 1
            if e > LAST - 5:
                break
            ips.append(ip), starts.append(s), ends.append(e), idxs.append(k)
            t = e + 1 + int(rng.integers(2, 40))          # at least 2 unlisted days, like tolerance 1
    return {"ip": np.array(ips, dtype=np.uint32), "start": np.array(starts, dtype=np.uint16),
            "end": np.array(ends, dtype=np.uint16), "idx": np.array(idxs, dtype=np.uint16)}


def brute(table, family, N, D):
    """Day-by-day totals: leaked, over, releases, reoffend, valid."""
    totals = dict(leaked=0, over=0, releases=0, reoffend=0, valid=0)
    for ip in np.unique(table["ip"]):
        m = table["ip"] == ip
        eps = list(zip(table["start"][m].astype(int), table["end"][m].astype(int)))
        listed = np.zeros(LAST + 1, dtype=bool)
        start_of = {}
        for s, e in eps:
            listed[s:e + 1] = True
            start_of[s] = s
        flag, block_end, ep_start, detected = False, -10**9, None, False
        for t in range(0, LAST + 1):
            # the block lapses the day after block_end
            if flag and t > block_end:
                flag = False
                if t <= END:
                    totals["releases"] += 1
                    window = listed[t:t + RETURN_WINDOW]
                    if t + RETURN_WINDOW - 1 <= LAST:
                        totals["valid"] += 1
                        totals["reoffend"] += int(window.any())
            if t > END:
                continue
            if listed[t]:
                if t in start_of:
                    ep_start = t
                    detected = flag                    # still blocked from before: blocked from the first day
                    if flag and family == "A":
                        block_end = t + N - 1          # a new listing renews the block
                blocked_now = flag
                if not blocked_now and not detected and t - ep_start >= D:
                    flag = True
                    detected = True
                    blocked_now = True
                    block_end = (t + N - 1) if family == "A" else (t + N)
                elif blocked_now and family == "B":
                    block_end = t + N
                totals["leaked"] += int(not blocked_now)
            else:
                totals["over"] += int(flag)
    return totals


@pytest.mark.parametrize("seed", range(40))
@pytest.mark.parametrize("family", ["A", "B"])
def test_vectorised_rules_match_the_day_by_day_simulation(seed, family):
    rng = np.random.default_rng(seed)
    table = random_table(rng)
    P = prepare(table, END, LAST)
    for N in (1, 3, 7, 20, 60):
        for D in (0, 1, 2, 5, 10):
            r = simulate(P, family, N, D)
            b = brute(table, family, N, D)
            got = dict(leaked=int(r["leaked"].sum()), over=int(r["over"].sum()), releases=int(r["release"].sum()),
                       reoffend=int(r["reoffend"].sum()), valid=int(r["valid"].sum()))
            assert got == b, (family, N, D, got, b)
