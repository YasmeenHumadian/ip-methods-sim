"""Recovery policies: when a blocked unit is released, simulated one day at a time for all units at once.

Every policy sees the same detector output (a unit is first flagged on a given day, or is re-blocked after a
caught attacker abuses again while unblocked) and differs only in when it lifts a block.

  none        a block, once placed, is never lifted (our reading of "no recovery")
  fixed N     block lasts N days from the day it was placed; a new abuse episode while blocked restarts the N days
              (family A in the real-data replay)
  decay       strength starts at 1, falls by half every H quiet days, any abuse resets it to 1; released below 0.1
  probation   block lasts while abusive plus Q quiet days (Q = 10); after release, 14 days in which one abusive day
              re-blocks at once; with doubling, each such violation doubles Q for the next block, a clean 14 days
              resets it
  appeal      no automatic release; each newly blocked innocent person appeals with chance `rate`; the appeal is decided
              5 days later and succeeds only if the unit has been quiet for those 5 days
  adaptive    block lasts while abusive plus Q quiet days, with Q read from the table learned on the real data
              (network type x episodes so far x length of the episode just ended); a flag with no episode behind it
              (a false flag, or a whole /24) uses the table's all-addresses N

Quiet-day rules release on day e + Q + 1 after the last abusive day e, as in the real-data replay.
"""

import numpy as np

from realdata.adaptive import length_bucket

K_MAX = 4
NEVER = -10**6


def policy_list(cfg, tables):
    """All policy settings, in a fixed order."""
    rc = cfg["recovery"]
    out = [{"name": "none", "kind": "none"}]
    out += [{"name": f"fixed_{n}", "kind": "fixed", "N": n} for n in rc["fixed_expiry_days"]]
    out += [{"name": f"decay_H{h}", "kind": "decay", "H": h, "below": rc["decay"]["release_below"]}
            for h in rc["decay"]["half_life_days"]]
    out += [{"name": f"probation_{'doubling' if d else 'flat'}", "kind": "probation", "doubling": bool(d),
             "base": rc["probation"]["base_quiet_days"], "window": rc["probation"]["window_days"]}
            for d in rc["probation"]["doubling"]]
    out += [{"name": f"appeal_{int(round(r * 1000)) / 10:g}pct", "kind": "appeal", "rate": r, "days": rc["appeal_days"]}
            for r in rc["appeal"]["rates"]]
    for i, target in enumerate(tables["targets"]):
        out.append({"name": f"adaptive_{int(round(target * 100))}pct", "kind": "adaptive", "table": tables["tables"][i],
                    "global_n": int(tables["global_n"][i])})
    return out


def simulate_policy(U, policy, rng, redetect_delay=1):
    """Run one policy over a set of units. Returns bool [K, T]: blocked on that day."""
    K, T = U.K, U.T
    kind = policy["kind"]
    blocked = np.zeros(K, dtype=bool)
    flagged = U.flagged0.copy()
    run_len = np.zeros(K, dtype=np.int32)
    prev_run = np.zeros(K, dtype=np.int32)
    prev_ab = np.zeros(K, dtype=bool)
    last_abuse = np.full(K, NEVER, dtype=np.int32)
    ep_count = np.zeros(K, dtype=np.int32)
    block_end = np.full(K, NEVER, dtype=np.int32)
    strength = np.ones(K)
    q = np.zeros(K, dtype=np.int32)
    prob_until = np.full(K, -1, dtype=np.int32)
    prob_q = np.full(K, policy.get("base", 0), dtype=np.int32)
    appeal_due = np.full(K, -1, dtype=np.int32)
    hist = np.zeros((K, T), dtype=bool)
    if kind == "adaptive":
        table = policy["table"]
        q[:] = policy["global_n"]
        has_type = U.type >= 0
    if kind == "decay":
        factor = 0.5 ** (1.0 / policy["H"])
    for t in range(T):
        ab = U.abuse[:, t]
        run_len = np.where(ab, prev_run + 1, 0).astype(np.int32)
        start = ab & ~prev_ab
        ended = ~ab & prev_ab
        ep_count += start
        last_abuse = np.where(ab, t, last_abuse)

        # ---- releases (state from the end of yesterday, information up to today)
        if kind == "fixed":
            renew = blocked & start
            block_end = np.where(renew, t + policy["N"] - 1, block_end)
            rel = blocked & (t > block_end)
        elif kind == "decay":
            strength = np.where(blocked, np.where(ab, 1.0, strength * factor), strength)
            rel = blocked & (strength < policy["below"])
        elif kind in ("probation", "adaptive"):
            if kind == "adaptive":
                k = np.minimum(ep_count, K_MAX) - 1
                look = ended & has_type & (ep_count >= 1)
                qn = table[np.maximum(U.type, 0), np.maximum(k, 0), length_bucket(prev_run)]
                q = np.where(look, qn, q)
            rel = blocked & (t - last_abuse > q)
        elif kind == "appeal":
            due = blocked & (appeal_due == t)
            rel = due & (last_abuse <= t - policy["days"])
            appeal_due = np.where(appeal_due == t, -1, appeal_due)
        else:
            rel = np.zeros(K, dtype=bool)
        blocked = blocked & ~rel
        if kind == "probation":
            prob_until = np.where(rel, t + policy["window"] - 1, prob_until)

        # ---- flags and re-blocks
        first = ~flagged & U.caught & (U.first_flag >= 0) & (t >= U.first_flag)
        redet = flagged & U.redetect_ok & ab & ~blocked & (run_len > redetect_delay)
        if kind == "probation":
            prob_re = flagged & ab & ~blocked & (t <= prob_until)
        else:
            prob_re = np.zeros(K, dtype=bool)
        trig = (first | redet | prob_re) & ~blocked
        if kind == "probation":
            viol = prob_re & trig
            if policy["doubling"]:
                prob_q = np.where(viol, np.minimum(prob_q * 2, 365), prob_q)
            q = np.where(trig, prob_q, q)
            prob_until = np.where(trig, -1, prob_until)
        blocked = blocked | trig
        flagged = flagged | trig
        if kind == "fixed":
            block_end = np.where(trig, t + policy["N"] - 1, block_end)
        elif kind == "decay":
            strength = np.where(trig, 1.0, strength)
        # a flag with no abuse behind it (a false flag, or a quiet unit flagged late) counts its quiet days from today
        if kind in ("probation", "adaptive"):
            last_abuse = np.where(trig & ~ab, np.maximum(last_abuse, t), last_abuse)
        if kind == "probation":
            clean = ~blocked & (prob_until >= 0) & (t > prob_until)
            prob_q = np.where(clean, policy["base"], prob_q)
            prob_until = np.where(clean, -1, prob_until)

        # ---- appeals
        if kind == "appeal":
            cont = blocked & ~trig
            newly = np.where(trig, U.w[:, t], np.where(cont, U.arr[:, t], 0))
            p = 1.0 - (1.0 - policy["rate"]) ** newly
            file = (newly > 0) & (appeal_due < 0) & (rng.random(K) < p)
            appeal_due = np.where(file, t + policy["days"], appeal_due)

        hist[:, t] = blocked
        prev_ab = ab
        prev_run = run_len
    return hist
