"""Release rules on real abuse episodes.

Treat each real abuse episode as a stretch of days on which an address really is abusive. A block
is placed on it, and a release rule decides when to lift it. We then count, per episode:

  leaked days        days the address is abusive and not blocked
  over-blocked days  days the address is blocked but not abusive (the days an innocent user, who shares
                     the address after the attacker has gone, would be locked out)
  re-offence         after a release, does the address turn up in the list again within 30 days?

Two families of rule, each with a parameter N (days):
  A  "N days after listing": block for N days from the start of the block, whether or not the abuse goes on.
  B  "N quiet days":         block while the address is listed, and keep it blocked until it has been
                             absent from the list for N days.

Detecting abuse takes D days. A new episode that finds the address unblocked leaks its first D days; an
episode that ends before D days is never blocked at all. An address still blocked from an earlier episode
is blocked from the first day. D is not in any of the 19 papers for this setting: the base value is 1 day
(the lists are daily) and 7 and 39 are tried (39 is about the 39.4 days BlackEye reports for its system).

The day numbers are counted from the first list day. All arithmetic is exact and vectorised over episodes.
"""

from dataclasses import dataclass

import numpy as np

RETURN_WINDOW = 30
NEVER = -10**6


@dataclass
class Prepared:
    n: int
    ip: np.ndarray
    s: np.ndarray            # first listed day
    e: np.ndarray            # last listed day, cut at the end of the window
    ns: np.ndarray           # first day of this address's next episode (anywhere in the data)
    has_next: np.ndarray
    end: int                 # last day of the window
    last_day: int            # last day we have a list for
    rows_by_rank: list
    idx: np.ndarray
    gap_next: np.ndarray     # unlisted days before the next episode, or -1


def prepare(table, window_end, last_day):
    """Arrange an episode table (sorted by address, then start) for the rule functions."""
    ip = table["ip"]
    s_all = table["start"].astype(np.int32)
    e_all = table["end"].astype(np.int32)
    n_all = len(ip)
    has_next_all = np.zeros(n_all, dtype=bool)
    has_next_all[:-1] = ip[:-1] == ip[1:]
    ns_all = np.zeros(n_all, dtype=np.int32)
    ns_all[:-1] = s_all[1:]
    keep = s_all <= window_end
    idx = table["idx"][keep].astype(np.int32)
    n = int(keep.sum())
    order = np.argsort(idx, kind="stable")
    sorted_idx = idx[order]
    bounds = np.nonzero(np.diff(sorted_idx))[0] + 1
    groups = np.split(order, bounds)
    e = np.minimum(e_all[keep], window_end)
    has_next = has_next_all[keep]
    ns = ns_all[keep]
    gap_next = np.where(has_next, ns - e_all[keep] - 1, -1)
    return Prepared(n=n, ip=ip[keep], s=s_all[keep], e=e, ns=ns, has_next=has_next, end=window_end,
                    last_day=last_day, rows_by_rank=groups, idx=idx, gap_next=gap_next)


def simulate(P, family, N, D):
    """Apply one rule to every episode. N is one number or one number per episode.

    Returns a dict of per-episode arrays: leaked, over, release (a release happened inside the
    window), reoffend (listed again within 30 days of it), valid (30 days after the release lie
    inside the data), blocked (the episode got a block at all).
    """
    if family not in ("A", "B"):
        raise ValueError("family must be 'A' or 'B'")
    n = P.n
    Narr = np.broadcast_to(np.asarray(N, dtype=np.int32), (n,)).copy()
    s, e = P.s, P.e
    L = e - s + 1
    has = np.zeros(n, dtype=bool)
    pb = np.zeros(n, dtype=bool)
    blk_end = np.full(n, NEVER, dtype=np.int32)
    for rows in P.rows_by_rank:
        if int(P.idx[rows[0]]) == 1:
            pbr = np.zeros(len(rows), dtype=bool)
        else:
            prev = rows - 1
            pbr = has[prev] & (s[rows] <= blk_end[prev])
        pb[rows] = pbr
        detected = pbr | (D < L[rows])
        has[rows] = detected
        start = np.where(pbr, s[rows], s[rows] + D)
        be = start + Narr[rows] - 1 if family == "A" else e[rows] + Narr[rows]
        blk_end[rows] = np.where(detected, be, NEVER)

    leaked = np.where(pb, 0, np.minimum(L, D)).astype(np.int64)
    room = np.where(P.has_next, P.ns - 1, P.end)          # last day before the next episode, or the window's end
    room = np.minimum(room, P.end)
    if family == "A":
        leaked = leaked + np.where(has, np.maximum(0, e - blk_end), 0)
        over = np.where(has, np.maximum(0, np.minimum(blk_end, room) - e), 0)
        release = blk_end + 1
        happened = has & (~P.has_next | (P.ns > blk_end)) & (release <= P.end)
        reoffend = (e >= release) | (P.has_next & (P.ns <= release + RETURN_WINDOW - 1))
    else:
        over = np.where(has, np.minimum(Narr, np.maximum(0, room - e)), 0)
        release = e + Narr + 1
        happened = has & (~P.has_next | (P.ns >= release)) & (release <= P.end)
        reoffend = P.has_next & (P.ns <= release + RETURN_WINDOW - 1)
    valid = happened & (release + RETURN_WINDOW - 1 <= P.last_day)
    return {"leaked": leaked, "over": over.astype(np.int64), "release": happened,
            "reoffend": happened & reoffend, "valid": valid, "blocked": has}


def summarise(P, result, mask):
    """Averages over the episodes selected by mask."""
    m = mask
    n_ep = int(m.sum())
    if n_ep == 0:
        return {"episodes": 0}
    valid = result["valid"] & m
    return {
        "episodes": n_ep,
        "leaked_per_episode": float(result["leaked"][m].mean()),
        "over_per_episode": float(result["over"][m].mean()),
        "releases": int((result["release"] & m).sum()),
        "reoffence_30d": float((result["reoffend"] & valid).sum() / valid.sum()) if valid.sum() else float("nan"),
    }
