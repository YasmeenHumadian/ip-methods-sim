"""One scoring file for every method and policy (so none gets a friendlier measure).

The headline counts people, not addresses. Innocent people are the spells in the world's user table: a person on an
address for some days, standing for `weight` people on a shared address. A person is harmed on every day their address
(or its /24, for the /24 rule) is blocked.

  innocent_user_days_blocked    sum over innocent people of the days they were blocked
  innocent_users_affected       innocent people blocked on at least one day
  median_days_per_affected      median days blocked among affected people (people-weighted)
  freed_within_{1,7,30}d        of the affected people, the share whose first block ended within that many days while
                                they were still on the address (a person who leaves, or the year ends, while still
                                blocked is not freed)
  ..._from_false_flags / _from_attacker_addresses
                                the same two counts split by where the block was: an address with no attacker, or an
                                address that had an attacker (innocent people sharing it or inheriting it)
  innocent_addresses_blocked    addresses with no attacker that were blocked on at least one day
  attacker_abuse_days / caught / leaked
                                abuse days of attacker addresses; those that fell on a blocked day; those that did not
  attacker_addresses_blocked_share, delay_to_block_days
                                share of attacker addresses ever blocked, and days from first abuse to first block
  attacker_blocked_days_without_abuse
                                days attacker addresses were blocked while not abusing
  precision / recall            at address level, for readers who compare with the papers
"""

import numpy as np


def weighted_median(values, weights):
    if len(values) == 0:
        return float("nan")
    order = np.argsort(values, kind="stable")
    v, w = values[order], weights[order]
    cw = np.cumsum(w)
    return float(v[np.searchsorted(cw, 0.5 * cw[-1])])


def score(world, U, hist, att_abuse):
    K, T = U.K, U.T
    cum = np.zeros((K, T + 1), dtype=np.int16)
    cum[:, 1:] = np.cumsum(hist, axis=1)
    out = {}

    # ---- innocent people
    m = U.spell_unit >= 0
    su = U.spell_unit[m]
    f = world.sp_from[m].astype(np.int64)
    t = world.sp_to[m].astype(np.int64)
    wt = world.sp_weight[m].astype(np.int64)
    days = (cum[su, t + 1] - cum[su, f]).astype(np.int64)
    hit = days > 0
    out["innocent_user_days_blocked"] = int((wt * days).sum())
    out["innocent_users_affected"] = int(wt[hit].sum())
    out["innocent_users_total"] = int(world.sp_weight.astype(np.int64).sum())
    # where the harm comes from: a flag on an address that had no attacker (a false flag), or a correct block on an
    # attacker's address that an innocent person was on while it was blocked (sharing it, or inheriting it)
    own = U.n_innocent_addr[su] == 0
    out["innocent_user_days_from_false_flags"] = int((wt * days)[~own].sum())
    out["innocent_user_days_from_attacker_addresses"] = int((wt * days)[own].sum())
    out["innocent_users_affected_by_false_flags"] = int(wt[hit & ~own].sum())
    out["innocent_users_affected_by_attacker_addresses"] = int(wt[hit & own].sum())
    out["median_days_per_affected"] = weighted_median(days[hit], wt[hit])
    # first block run inside each affected spell
    pad = np.zeros((K, 1), dtype=bool)
    d = np.diff(np.concatenate([pad, hist, pad], axis=1).astype(np.int8), axis=1)
    r_u, r_s = np.nonzero(d == 1)
    _, r_e1 = np.nonzero(d == -1)               # run covers days r_s .. r_e1 - 1
    r_e = r_e1 - 1
    key_end = r_u.astype(np.int64) * (T + 1) + r_e
    q = su.astype(np.int64) * (T + 1) + f
    idx = np.searchsorted(key_end, q, side="left")
    idx_c = np.minimum(idx, max(len(key_end) - 1, 0))
    ok = hit & (idx < len(key_end))
    if len(key_end):
        ok &= (r_u[idx_c] == su) & (r_s[idx_c] <= t)
    first_block = np.maximum(r_s[idx_c], f) if len(key_end) else f
    run_end = r_e[idx_c] if len(key_end) else f
    length = run_end - first_block + 1
    freed = ok & (run_end < t)
    tot = max(int(wt[hit].sum()), 1)
    for dd in (1, 7, 30):
        out[f"freed_within_{dd}d"] = float(wt[freed & (length <= dd)].sum() / tot) if hit.any() else float("nan")

    # ---- addresses and attackers
    ever = hist.any(axis=1)
    out["innocent_addresses_blocked"] = int(U.n_innocent_addr[ever].sum())
    out["attacker_addresses"] = int(len(world.attacker_addr))
    au = U.att_unit
    has = au >= 0
    a_hist = np.zeros_like(att_abuse)
    a_hist[has] = hist[au[has]]
    abuse_days = int(att_abuse.sum())
    caught = int((att_abuse & a_hist).sum())
    out["attacker_abuse_days"] = abuse_days
    out["attacker_abuse_days_caught"] = caught
    out["attacker_abuse_days_leaked"] = abuse_days - caught
    out["attacker_blocked_days_without_abuse"] = int((a_hist & ~att_abuse).sum())
    a_ever = a_hist.any(axis=1)
    out["attacker_addresses_blocked_share"] = float(a_ever.mean()) if len(a_ever) else float("nan")
    first_day = np.where(a_ever, a_hist.argmax(axis=1), -1)
    delay = first_day[a_ever] - world.attacker_from[a_ever].astype(int)
    out["delay_to_block_days"] = float(delay.mean()) if a_ever.any() else float("nan")
    tp = int(a_ever.sum())
    fp = out["innocent_addresses_blocked"]
    out["recall"] = tp / max(len(a_ever), 1)
    out["precision"] = tp / max(tp + fp, 1)
    return out
