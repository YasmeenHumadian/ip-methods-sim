"""E4: the /24 rule on the real lists, compared with what Likhomanov & Poliukh (2020) report.

Rule (their idea): block the whole /24 (256 addresses) once N of its addresses are listed. We use their N
values 1, 10 and 15 (config detectors.slash24.n_values).

Two things are measured from the real daily lists, over the test window and over all four years:

  space ratio      address space under block / addresses actually listed, averaged over days.
                   The paper says blocking the /24 of every listed address gives a list about 150 times bigger
                   than the real blacklist (N = 1).
  new listings     of the addresses that appear in the list for the first time in the window, the share whose
                   /24 was already blocked the day before (the rule catches them in advance), and the share
                   whose /24 had never had any address listed before. The paper reports 50.3% of new listings
                   come from /24s with no earlier listing.

The all_days window counts every address listed on day 0 as "new", so read its new-listing columns with that in mind
(after_first_year leaves a year for the lists to warm up). Caveats written into the output: the space ratio counts address space, not users, so it is an upper bound on
harm; our lists are the worst abusers (AbuseIPDB-based), not a full blacklist, so ratios differ from the paper.

Run:  python realdata/slash24.py        Writes outputs/tables/E4_slash24.csv
"""

import csv
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

TABLES = ROOT / "outputs" / "tables"
BLOCK_SIZE = 256
DAYS_SPAN = 4000                                   # larger than any day index, to build sortable keys


def block_events(table):
    """Sorted +1/-1 events per /24, with the running count of listed addresses after each event."""
    block = (table["ip"].astype(np.int64) >> 8)
    s = table["start"].astype(np.int64)
    e = table["end"].astype(np.int64) + 1          # the count drops the day after the last listed day
    keys = np.concatenate([block * DAYS_SPAN + s, block * DAYS_SPAN + e])
    delta = np.concatenate([np.ones(len(block), dtype=np.int32), -np.ones(len(block), dtype=np.int32)])
    order = np.argsort(keys, kind="stable")
    keys, delta = keys[order], delta[order]
    count = np.cumsum(delta)                       # every /24's events sum to zero, so this is the per-/24 count
    return keys, count


def count_at(keys, count, block, day):
    """Listed addresses in each given /24 on each given day."""
    q = block.astype(np.int64) * DAYS_SPAN + day
    i = np.searchsorted(keys, q, side="right")
    out = np.where(i > 0, count[np.maximum(i - 1, 0)], 0)
    same_block = np.where(i > 0, keys[np.maximum(i - 1, 0)] // DAYS_SPAN == block, False)
    return np.where(same_block, out, 0)


def blocked_days(keys, count, n, a, b):
    """Sum over /24s of days in [a, b] on which the /24 has at least n listed addresses."""
    d0 = keys[:-1] % DAYS_SPAN
    d1 = keys[1:] % DAYS_SPAN
    same = (keys[:-1] // DAYS_SPAN) == (keys[1:] // DAYS_SPAN)
    held = count[:-1] >= n
    lo = np.maximum(d0, a)
    hi = np.minimum(d1, b + 1)
    return int(np.where(same & held, np.maximum(hi - lo, 0), 0).sum())


def listed_address_days(table, a, b):
    s = table["start"].astype(np.int64)
    e = table["end"].astype(np.int64)
    return int(np.maximum(np.minimum(e, b) - np.maximum(s, a) + 1, 0).sum())


def run(table, windows, n_values):
    keys, count = block_events(table)
    block = (table["ip"].astype(np.int64) >> 8)
    start = table["start"].astype(np.int64)
    first = table["idx"] == 1
    # earliest first-listing day of each /24
    order = np.argsort(block, kind="stable")
    b_sorted, s_sorted = block[order], start[order]
    uniq, first_pos = np.unique(b_sorted, return_index=True)
    earliest = np.minimum.reduceat(s_sorted, first_pos)
    block_first_day = earliest[np.searchsorted(uniq, block)]
    rows = []
    for wname, (a, b) in windows.items():
        days = b - a + 1
        listed = listed_address_days(table, a, b)
        new = first & (start >= a) & (start <= b)
        n_new = int(new.sum())
        never_before = float((block_first_day[new] >= start[new]).mean())
        for n in n_values:
            bd = blocked_days(keys, count, n, a, b)
            prior = count_at(keys, count, block[new], start[new] - 1)
            pre = float((prior >= n).mean())
            rows.append({
                "window": wname, "N": n, "days": days,
                "listed_addresses_per_day": listed / days,
                "blocked_24s_per_day": bd / days,
                "address_space_blocked_per_day": bd * BLOCK_SIZE / days,
                "space_ratio_blocked_to_listed": (bd * BLOCK_SIZE) / listed,
                "new_addresses": n_new,
                "new_addresses_whose_24_was_already_blocked": pre,
                "new_addresses_from_24s_never_listed_before": never_before,
            })
    return rows


def main():
    from realdata.e1_e2 import load
    cfg, table, types, first_day, last_day, w_end = load(1)
    rd = cfg["real_data"]
    a = (rd["test_start"] - first_day).days
    windows = {"test_window": (a, w_end), "after_first_year": (365, w_end), "all_days": (0, w_end)}
    rows = run(table, windows, cfg["detectors"]["slash24"]["n_values"])
    TABLES.mkdir(parents=True, exist_ok=True)
    with open(TABLES / "E4_slash24.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})
    for r in rows:
        print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()})


if __name__ == "__main__":
    main()
