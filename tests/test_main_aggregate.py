"""The aggregation maths on a tiny hand-made grid."""

import numpy as np
import pandas as pd
import pytest

from main_sim.aggregate import ci, paired_methods, paired_vs_none, summary


def test_ci_matches_the_t_interval_by_hand():
    m, lo, hi, n = ci([1.0, 2.0, 3.0, 4.0, 5.0])
    assert (m, n) == (3.0, 5)
    half = 2.7764451 * (np.std([1, 2, 3, 4, 5], ddof=1) / np.sqrt(5))        # t(0.975, 4 df)
    assert lo == pytest.approx(3 - half, rel=1e-5) and hi == pytest.approx(3 + half, rel=1e-5)
    assert np.isnan(ci([7.0])[1])


def grid():
    rows = []
    for seed in (1, 2, 3):
        for method, scale in (("logistic", 1.0), ("crosscheck", 2.0)):
            for policy, f in (("none", 1.0), ("fixed_10", 0.25)):
                rows.append({"seed": seed, "method": method, "policy": policy,
                             "innocent_user_days_blocked": 1000.0 * scale * f * (1 + 0.1 * seed),
                             "innocent_users_affected": 100.0 * scale * f, "attacker_abuse_days_leaked": 50.0 + 10 * (policy != "none")})
    return pd.DataFrame(rows)


def test_summary_averages_over_seeds():
    s = summary(grid(), ["innocent_user_days_blocked"])
    r = s[(s.method == "logistic") & (s.policy == "none")].iloc[0]
    assert r["innocent_user_days_blocked"] == pytest.approx(1000 * 1.2)
    assert r["seeds"] == 3


def test_paired_difference_against_no_recovery():
    p = paired_vs_none(grid())
    r = p[(p.method == "crosscheck") & (p.policy == "fixed_10")].iloc[0]
    # fixed_10 is a quarter of none within every seed: the change is -75% of none, averaged over seeds
    assert r["user_days_share_of_none"] == pytest.approx(0.25)
    assert r["innocent_user_days_blocked_change"] == pytest.approx(-0.75 * 2000 * 1.2)
    assert r["attacker_abuse_days_leaked_change"] == pytest.approx(10)


def test_paired_ratio_between_methods():
    p = paired_methods(grid(), "none", "logistic")
    r = p[p.method == "crosscheck"].iloc[0]
    assert r["ratio_user_days"] == pytest.approx(2.0)
