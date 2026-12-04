import numpy as np

from realdata.network_type import CLOUD, HOME_ISP, MOBILE, OTHER, classify, lookup


def test_known_organisations_get_the_expected_type():
    assert classify("DigitalOcean, LLC") == CLOUD
    assert classify("Hetzner Online GmbH") == CLOUD
    assert classify("Deutsche Telekom AG") == HOME_ISP
    assert classify("Comcast Cable Communications, LLC") == HOME_ISP
    assert classify("Turkcell A.S.") == MOBILE
    assert classify("Mobile Telecommunications Company K.S.C.P.") == MOBILE


def test_cloud_wins_over_isp_words():
    # "Internet" would say home ISP, "hosting" must win
    assert classify("Example Internet Hosting Ltd") == CLOUD


def test_unknown_and_empty_names_are_other():
    assert classify("-") == OTHER
    assert classify("") == OTHER
    assert classify(None) == OTHER
    assert classify("Driftnet Ltd") == OTHER


def test_lookup_returns_other_for_addresses_not_in_the_table():
    ips = np.array([10, 20, 30], dtype=np.uint32)
    types = np.array([CLOUD, MOBILE, HOME_ISP], dtype=np.uint8)
    got = lookup(np.array([20, 25, 30, 5, 99], dtype=np.uint32), ips, types)
    assert got.tolist() == [MOBILE, OTHER, HOME_ISP, OTHER, OTHER]
