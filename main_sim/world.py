"""The simulated world: 100,000 addresses, 365 days, innocent users and attackers.

Every number comes from config/main.yaml, where each is tagged with its source (a paper, the real data, or
our own assumption). What this file adds is the logic that joins them:

  Addresses     a share are SHARED (many users at once: NAT, campus, mobile gateway), the rest carry one user
                at a time. Types follow the config: shared addresses 82/14/4 home ISP/cloud/other (Hsu et al.,
                traffic shares applied to addresses, an assumption); other addresses follow the type mix of the
                real lists (assumption).
  Users         a non-shared address changes hands at random (daily chance set by its median time to
                reassignment: fixed lines 100 days, mobile 1 day, "fast" home ISPs 1.5 days, Padmanabhan et al.
                2020); every new occupant is a new person. A shared address keeps its pool of users all year,
                heavy-tailed, solved so shared addresses carry exactly 41.1% of users (Hsu et al.).
  Attackers     10% of non-shared addresses and 2% of shared ones host an attacker (assumptions). An attacker
                replays the full listing history of a real address of the same network type, starting on a random
                day of the year, so how long attackers stay and when they come back are real. On a non-shared
                address the attacker is the occupant from its first to its last abuse day; innocent occupants
                come before and after. On a shared address the attacker is one user among many.

A block hurts an innocent person on any day their address is blocked, whether they share it with an attacker
now or inherit it after the attacker has gone. The world only says who is where and when; detection methods
and recovery policies (Step 4) decide what is blocked.

Days are numbered 0 to days-1. All spans are inclusive.
"""

from dataclasses import dataclass

import numpy as np

TYPES = ("home_isp", "mobile", "cloud", "other")
HOME, MOBILE, CLOUD, OTHER = range(4)
CHUNK = 20000


@dataclass
class World:
    n: int
    days: int
    seed: int
    addr_type: np.ndarray          # int8[n]
    shared: np.ndarray             # bool[n]
    pool: np.ndarray               # int32[n]: users on a shared address (0 for the rest)
    attacker_addr: np.ndarray      # int32[A]
    attacker_from: np.ndarray      # int16[A]: first abuse day
    attacker_to: np.ndarray        # int16[A]: last abuse day
    ep_addr: np.ndarray            # int32[E]: abuse episodes, sorted by address then start
    ep_start: np.ndarray           # int16[E]
    ep_end: np.ndarray             # int16[E]
    sp_addr: np.ndarray            # int32[S]: innocent user spells (one person on one address)
    sp_from: np.ndarray            # int16[S]
    sp_to: np.ndarray              # int16[S]
    sp_weight: np.ndarray          # int32[S]: people the spell stands for (pool size on a shared address, else 1)
    is_attacker: np.ndarray        # bool[n]

    def summary(self):
        ns = ~self.shared
        users_day = self.users_present(self.days // 2)
        return {
            "addresses": self.n,
            "shared_addresses": int(self.shared.sum()),
            "share_of_addresses_shared": float(self.shared.mean()),
            "share_of_users_on_shared_nominal": float(self.pool.sum() / (self.pool.sum() + ns.sum())),
            "share_of_innocent_users_on_shared_mid_year": float(users_day[1] / users_day.sum()),
            "attacker_addresses": int(self.is_attacker.sum()),
            "episodes": int(len(self.ep_addr)),
            "spells": int(len(self.sp_addr)),
        }

    def users_present(self, day):
        """Innocent people present on `day`: (on non-shared addresses, on shared addresses)."""
        here = (self.sp_from <= day) & (self.sp_to >= day)
        w = np.where(here, self.sp_weight, 0)
        on_shared = self.shared[self.sp_addr]
        return np.array([w[~on_shared].sum(), w[on_shared].sum()])


def exact_counts(total, shares):
    """Split `total` into integers that follow `shares` as closely as possible and sum to total."""
    shares = np.asarray(shares, dtype=float)
    raw = shares / shares.sum() * total
    base = np.floor(raw).astype(int)
    rest = total - base.sum()
    order = np.argsort(-(raw - base))
    base[order[:rest]] += 1
    return base


def solve_pool_sizes(rng, n_shared, target_total, sigma, users_min):
    """Lognormal users per shared address, centre solved so the pool sizes add up to target_total."""
    z = rng.standard_normal(n_shared)

    def total(mu):
        return int(np.maximum(users_min, np.rint(np.exp(mu + sigma * z))).sum())

    lo, hi = -5.0, 15.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if total(mid) < target_total:
            lo = mid
        else:
            hi = mid
    sizes = np.maximum(users_min, np.rint(np.exp(hi + sigma * z))).astype(np.int64)
    # make the sum exact by nudging the largest pools by one
    gap = int(target_total - sizes.sum())
    if gap != 0:
        order = np.argsort(-sizes)
        k = 0
        while gap != 0:
            j = order[k % n_shared]
            step = 1 if gap > 0 else -1
            if sizes[j] + step >= users_min:
                sizes[j] += step
                gap -= step
            k += 1
    return sizes.astype(np.int32)


def change_events(rng, medians, days):
    """Days on which each address gets a new occupant. A new occupant arrives on a given day with chance
    q = 1 - 0.5 ** (1 / median) (so the time between changes has the stated median). Returns (address, day)
    pairs, day in 1..days-1, sorted by address then day."""
    q = 1.0 - 0.5 ** (1.0 / np.asarray(medians, dtype=float))
    out_a, out_d = [], []
    for lo in range(0, len(q), CHUNK):
        hi = min(lo + CHUNK, len(q))
        hit = rng.random((hi - lo, days - 1)) < q[lo:hi, None]
        a, d = np.nonzero(hit)
        out_a.append(a + lo)
        out_d.append(d + 1)
    if not out_a:
        return np.zeros(0, dtype=np.int64), np.zeros(0, dtype=np.int64)
    return np.concatenate(out_a), np.concatenate(out_d)


def make_spells(addr_ids, ev_a, ev_d, days):
    """Occupant spells for non-shared addresses: one spell between consecutive changes."""
    k = len(addr_ids)
    counts = np.bincount(ev_a, minlength=k)
    n_sp = counts + 1
    sp_local = np.repeat(np.arange(k), n_sp)
    first = np.cumsum(n_sp) - n_sp
    frm = np.zeros(int(n_sp.sum()), dtype=np.int32)
    is_first = np.zeros(len(frm), dtype=bool)
    is_first[first] = True
    frm[~is_first] = ev_d
    to = np.empty_like(frm)
    to[:-1] = frm[1:] - 1
    last = np.cumsum(n_sp) - 1
    to[last] = days - 1
    return addr_ids[sp_local], frm, to


def draw_attackers(rng, types, chains, days):
    """Replay a real address's listing history for each attacker. `types` gives each attacker's network type.
    Returns per-attacker (first, last) abuse days and the episode arrays (attacker index, start, end)."""
    n_att = len(types)
    s0 = rng.integers(0, days, size=n_att)
    ep_att, ep_s, ep_e = [], [], []
    for t in range(4):
        who = np.nonzero(types == t)[0]
        if len(who) == 0:
            continue
        off, ln, rs, re_ = chains[t]
        pick = rng.integers(0, len(off), size=len(who))
        lens = ln[pick]
        owner = np.repeat(who, lens)
        base = np.repeat(off[pick], lens)
        within = np.arange(int(lens.sum())) - np.repeat(np.cumsum(lens) - lens, lens)
        idx = base + within
        start = s0[owner] + rs[idx].astype(np.int64)
        end = s0[owner] + re_[idx].astype(np.int64)
        keep = start <= days - 1
        ep_att.append(owner[keep])
        ep_s.append(start[keep])
        ep_e.append(np.minimum(end[keep], days - 1))
    ep_att = np.concatenate(ep_att)
    ep_s = np.concatenate(ep_s)
    ep_e = np.concatenate(ep_e)
    order = np.lexsort((ep_s, ep_att))
    ep_att, ep_s, ep_e = ep_att[order], ep_s[order], ep_e[order]
    last = np.full(n_att, -1, dtype=np.int64)
    np.maximum.at(last, ep_att, ep_e)
    return s0, last, ep_att, ep_s, ep_e


def generate(cfg, seed, chains, nonshared_mix):
    """Build one world. `chains` is per network type (offsets, lengths, relative starts, relative ends) of real
    listing histories; `nonshared_mix` is the type mix of non-shared addresses (real data)."""
    rng = np.random.default_rng([cfg["run"]["seed_base"], seed])
    n, days = cfg["world"]["n_addresses"], cfg["world"]["days"]
    sa, ra, at = cfg["shared_addresses"], cfg["reassignment"], cfg["attackers"]

    n_shared = int(round(sa["share_of_addresses"] * n))
    n_ns = n - n_shared
    perm = rng.permutation(n)
    shared_ids = np.sort(perm[:n_shared])
    ns_ids = np.sort(perm[n_shared:])
    shared = np.zeros(n, dtype=bool)
    shared[shared_ids] = True

    addr_type = np.zeros(n, dtype=np.int8)
    mix_s = [sa["network_mix"]["home_isp"], 0.0, sa["network_mix"]["cloud"], sa["network_mix"]["other"]]
    t_sh = np.repeat(np.arange(4), exact_counts(n_shared, mix_s))
    addr_type[shared_ids] = rng.permutation(t_sh)
    t_ns = np.repeat(np.arange(4), exact_counts(n_ns, nonshared_mix))
    addr_type[ns_ids] = rng.permutation(t_ns)

    # users on shared addresses: heavy-tailed, summing to the share of users in the config
    target_users = int(round(sa["share_of_users"] / (1 - sa["share_of_users"]) * n_ns))
    pool = np.zeros(n, dtype=np.int32)
    pool[shared_ids] = solve_pool_sizes(rng, n_shared, target_users, sa["users_sigma"], sa["users_min"])

    # attackers
    is_att = np.zeros(n, dtype=bool)
    n_att_ns = int(round(at["share_of_nonshared"] * n_ns))
    n_att_sh = int(round(at["shared_attack_rate"] * n_shared))
    is_att[rng.choice(ns_ids, n_att_ns, replace=False)] = True
    is_att[rng.choice(shared_ids, n_att_sh, replace=False)] = True
    att_addr = np.nonzero(is_att)[0].astype(np.int32)
    s0, last, e_att, e_s, e_e = draw_attackers(rng, addr_type[att_addr], chains, days)

    # occupant spells on non-shared addresses
    med = np.where(addr_type[ns_ids] == MOBILE, ra["mobile_median_days"], ra["fixed_line_median_days"]).astype(float)
    fast = (addr_type[ns_ids] == HOME) & (rng.random(n_ns) < ra["fast_isp_share_of_home_isp"])
    med[fast] = ra["fast_isp_median_days"]
    ev_a, ev_d = change_events(rng, med, days)
    sp_a, sp_f, sp_t = make_spells(ns_ids, ev_a, ev_d, days)
    # attacker addresses: innocent occupants only before the first and after the last abuse day
    a0 = np.full(n, 10**6, dtype=np.int64)
    a1 = np.full(n, -1, dtype=np.int64)
    a0[att_addr], a1[att_addr] = s0, last
    att_sp = is_att[sp_a]
    keep_plain = ~att_sp
    ia = np.nonzero(att_sp)[0]
    left_to = np.minimum(sp_t[ia], a0[sp_a[ia]] - 1)
    left_ok = sp_f[ia] <= left_to
    right_from = np.maximum(sp_f[ia], a1[sp_a[ia]] + 1)
    right_ok = right_from <= sp_t[ia]
    spell_addr = np.concatenate([sp_a[keep_plain], sp_a[ia][left_ok], sp_a[ia][right_ok], shared_ids])
    spell_from = np.concatenate([sp_f[keep_plain], sp_f[ia][left_ok], right_from[right_ok], np.zeros(n_shared, dtype=np.int64)])
    spell_to = np.concatenate([sp_t[keep_plain], left_to[left_ok], sp_t[ia][right_ok], np.full(n_shared, days - 1)])
    weight = np.concatenate([np.ones(len(sp_a[keep_plain]) + int(left_ok.sum()) + int(right_ok.sum()), dtype=np.int32),
                             pool[shared_ids] - is_att[shared_ids].astype(np.int32)])
    order = np.lexsort((spell_from, spell_addr))

    return World(
        n=n, days=days, seed=seed, addr_type=addr_type, shared=shared, pool=pool, attacker_addr=att_addr,
        attacker_from=s0.astype(np.int16), attacker_to=last.astype(np.int16),
        ep_addr=att_addr[e_att].astype(np.int32), ep_start=e_s.astype(np.int16), ep_end=e_e.astype(np.int16),
        sp_addr=spell_addr[order].astype(np.int32), sp_from=spell_from[order].astype(np.int16),
        sp_to=spell_to[order].astype(np.int16), sp_weight=weight[order], is_attacker=is_att,
    )
