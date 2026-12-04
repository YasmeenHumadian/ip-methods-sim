"""Detection methods: who gets flagged, and when.

A method turns a world into UNITS to block. For an address-level method a unit is one address: every attacker
address, plus the innocent addresses the method wrongly flags. For the /24 rule a unit is a block of 256 addresses.
The recovery engine (recovery.py) then decides, day by day, when each unit is blocked and released.

Methods (settings come from config detectors, each tagged there with its source):
  human         recall 25%, precision 90%, blacklisting takes 66.2 days on average   (Jeon & Tak 2022, BlackEye)
  crosscheck    Lewis et al. 2020 style: recall 86% and shared-address error 11.8% from our earlier prototype run
  logistic      BlackEye style with label cleansing: recall 85.3%, precision 97.4%, shared error 0.5% (prototype run)
  huang_*       a stand-in that errs at the rates Huang et al. 2023 report (TPR 94.56% at FPR 0.1%; 99.85% at 1%)
  slash24_N*    Likhomanov & Poliukh 2020: block the whole /24 once N of its addresses are listed (N = 1, 10, 15).
                Built and tested here but OFF in the main grid (config detectors.slash24.simulate): in a 100,000-address
                world with 10% attackers every /24 holds attackers, so the rule would block the whole world. It is
                measured on the real lists in E4 instead.

Our modelling choices (all in main_assumptions.md): each address is scored once, so an attacker is caught or missed
for the whole year and an innocent address is wrongly flagged or not, on a random day; a caught attacker is blocked
after an exponential delay with the method's mean (66.2 days for the human baseline, 39.4 for automatic methods)
counted from its first abuse day; precision fixes how many innocent addresses a method flags (false flags =
caught attackers x (1 - precision) / precision); shared addresses use the shared-address error rate, scaled by the
multiplier in the config.
"""

from dataclasses import dataclass

import numpy as np

BLOCK = 256


@dataclass
class Units:
    K: int
    T: int
    abuse: np.ndarray            # bool [K, T]: the unit is abusive on that day
    caught: np.ndarray           # bool [K]: the method can flag this unit
    first_flag: np.ndarray       # int32 [K]: day of the first flag, -1 if flagged only through abuse (blocks)
    flagged0: np.ndarray         # bool [K]: already known to the method on day 0
    redetect_ok: np.ndarray      # bool [K]: can be blocked again after abusing while unblocked
    type: np.ndarray             # int8 [K]: network type, -1 for blocks
    w: np.ndarray                # int32 [K, T]: innocent people on the unit that day
    arr: np.ndarray              # int32 [K, T]: innocent people arriving that day
    n_innocent_addr: np.ndarray  # int32 [K]: innocent addresses the unit stands for
    att_unit: np.ndarray         # int32 [A]: unit that covers each attacker address (-1 if none)
    spell_unit: np.ndarray       # int32 [S]: unit covering each innocent spell (-1 if none)


def attacker_abuse(world):
    """bool [A, T]: for each attacker address, the days it abuses."""
    A, T = len(world.attacker_addr), world.days
    row = np.searchsorted(world.attacker_addr, world.ep_addr)
    diff = np.zeros((A, T + 1), dtype=np.int16)
    np.add.at(diff, (row, world.ep_start.astype(int)), 1)
    np.add.at(diff, (row, world.ep_end.astype(int) + 1), -1)
    return np.cumsum(diff[:, :T], axis=1) > 0


def people_matrices(world, spell_unit, K):
    """Innocent people present on each unit each day, and arriving each day."""
    T = world.days
    m = spell_unit >= 0
    u = spell_unit[m]
    f = world.sp_from[m].astype(int)
    t = world.sp_to[m].astype(int)
    wt = world.sp_weight[m].astype(np.int64)
    diff = np.zeros((K, T + 1), dtype=np.int64)
    np.add.at(diff, (u, f), wt)
    np.add.at(diff, (u, t + 1), -wt)
    w = np.cumsum(diff[:, :T], axis=1).astype(np.int32)
    arr = np.zeros((K, T), dtype=np.int64)
    np.add.at(arr, (u, f), wt)
    return w, arr.astype(np.int32)


def method_list(cfg):
    """The detection settings, in a fixed order (the order is part of the random seed)."""
    d = cfg["detectors"]
    delay_sys = d["system_days_to_blacklist"]
    out = [
        {"name": "human", "kind": "address", "recall": d["human"]["recall"], "precision": d["human"]["precision"],
         "delay": d["human"]["days_to_blacklist"], "fpr_shared": None},
        {"name": "crosscheck", "kind": "address", "recall": d["crosscheck"]["recall_mini"], "fpr": d["crosscheck"]["fpr_ordinary"],
         "delay": delay_sys, "fpr_shared": d["crosscheck"]["fpr_shared_mini"]},
        {"name": "logistic", "kind": "address", "recall": d["logistic_cleansed"]["recall_mini"],
         "precision": d["logistic_cleansed"]["precision_mini"], "delay": delay_sys,
         "fpr_shared": d["logistic_cleansed"]["fpr_shared_mini"]},
    ]
    for i, op in enumerate(d["huang_style"]["operating_points"]):
        out.append({"name": f"huang_{'precise' if i == 0 else 'sensitive'}", "kind": "address", "recall": op["tpr"], "fpr": op["fpr"],
                    "delay": delay_sys, "fpr_shared": None})
    if d["slash24"].get("simulate", False):          # off in the main grid: see config detectors.slash24.simulate
        for n in d["slash24"]["n_values"]:
            out.append({"name": f"slash24_N{n}", "kind": "block", "N": n})
    for i, m in enumerate(out):
        m["index"] = i
    return out


def false_flag_rates(setting, prevalence, multiplier):
    """(ordinary, shared) chance an innocent address is wrongly flagged."""
    if "fpr" in setting:
        ordinary = setting["fpr"]
    else:                                                    # from precision: false flags = caught x (1 - p) / p
        p, r = setting["precision"], setting["recall"]
        ordinary = r * prevalence * (1 - p) / p / (1 - prevalence)
    shared = setting["fpr_shared"] if setting["fpr_shared"] is not None else ordinary
    return ordinary, shared * multiplier


def build_units(world, setting, cfg, seed, att_abuse):
    if setting["kind"] == "block":
        return _block_units(world, setting["N"], att_abuse)
    return _address_units(world, setting, cfg, seed, att_abuse)


def _address_units(world, setting, cfg, seed, att_abuse):
    rng = np.random.default_rng([cfg["run"]["seed_base"], seed, 1000 + setting["index"]])
    n, T = world.n, world.days
    att = world.attacker_addr
    A = len(att)
    caught = rng.random(A) < setting["recall"]
    delay = np.maximum(1, np.ceil(rng.exponential(setting["delay"], size=A))).astype(np.int64)
    first_att = np.where(caught, world.attacker_from.astype(np.int64) + delay, -1)
    ordinary, shared = false_flag_rates(setting, A / n, cfg["detectors"]["shared_error_multiplier"])
    p_fp = np.where(world.shared, shared, ordinary)
    flagged = (rng.random(n) < p_fp) & ~world.is_attacker
    fp_addr = np.nonzero(flagged)[0]
    fp_day = rng.integers(0, T, size=len(fp_addr))
    addr = np.concatenate([att, fp_addr]).astype(np.int64)
    K = len(addr)
    abuse = np.zeros((K, T), dtype=bool)
    abuse[:A] = att_abuse
    addr_unit = np.full(n, -1, dtype=np.int32)
    addr_unit[addr] = np.arange(K)
    spell_unit = addr_unit[world.sp_addr]
    w, arr = people_matrices(world, spell_unit, K)
    return Units(
        K=K, T=T, abuse=abuse,
        caught=np.concatenate([caught, np.ones(len(fp_addr), dtype=bool)]),
        first_flag=np.concatenate([first_att, fp_day]).astype(np.int32),
        flagged0=np.zeros(K, dtype=bool),
        redetect_ok=np.concatenate([caught, np.zeros(len(fp_addr), dtype=bool)]),
        type=world.addr_type[addr].astype(np.int8), w=w, arr=arr,
        n_innocent_addr=np.concatenate([np.zeros(A, dtype=np.int32), np.ones(len(fp_addr), dtype=np.int32)]),
        att_unit=np.arange(A, dtype=np.int32), spell_unit=spell_unit,
    )


def _block_units(world, N, att_abuse):
    n, T = world.n, world.days
    blk = np.arange(n) // BLOCK
    n_blk = int(blk.max()) + 1
    members = np.bincount(blk, minlength=n_blk)
    att_blk = blk[world.attacker_addr]
    count = np.zeros((n_blk, T), dtype=np.int16)
    order = np.argsort(att_blk, kind="stable")
    sb = att_blk[order]
    first = np.nonzero(np.concatenate([[True], sb[1:] != sb[:-1]]))[0]
    count[sb[first]] = np.add.reduceat(att_abuse[order].astype(np.int16), first, axis=0)
    signal = count >= N
    units = np.nonzero(signal.any(axis=1))[0]
    K = len(units)
    blk_unit = np.full(n_blk, -1, dtype=np.int32)
    blk_unit[units] = np.arange(K)
    spell_unit = blk_unit[blk[world.sp_addr]]
    w, arr = people_matrices(world, spell_unit, K)
    n_att_blk = np.bincount(att_blk, minlength=n_blk)
    return Units(
        K=K, T=T, abuse=signal[units], caught=np.ones(K, dtype=bool), first_flag=np.full(K, -1, dtype=np.int32),
        flagged0=np.ones(K, dtype=bool), redetect_ok=np.ones(K, dtype=bool), type=np.full(K, -1, dtype=np.int8),
        w=w, arr=arr, n_innocent_addr=(members - n_att_blk)[units].astype(np.int32),
        att_unit=blk_unit[att_blk], spell_unit=spell_unit,
    )
