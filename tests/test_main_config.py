import copy
from datetime import date

import pytest

from main_sim.config import check_config, load_config


@pytest.fixture
def cfg():
    return load_config()


def test_default_config_loads_and_matches_the_plan(cfg):
    assert cfg["world"]["n_addresses"] == 100_000
    assert cfg["world"]["days"] == 365
    assert cfg["run"]["n_seeds"] == 20
    assert cfg["shared_addresses"]["share_of_addresses"] == pytest.approx(0.016)
    assert cfg["shared_addresses"]["share_of_users"] == pytest.approx(0.411)
    assert cfg["attackers"]["share_of_nonshared"] == pytest.approx(0.10)
    assert cfg["attackers"]["shared_attack_rate"] == pytest.approx(0.02)


def test_paper_numbers_are_exactly_as_in_the_papers(cfg):
    det = cfg["detectors"]
    assert det["human"]["recall"] == 0.25 and det["human"]["precision"] == 0.90
    assert det["human"]["days_to_blacklist"] == 66.2 and det["system_days_to_blacklist"] == 39.4
    points = {(p["tpr"], p["fpr"]) for p in det["huang_style"]["operating_points"]}
    assert points == {(0.9456, 0.001), (0.9985, 0.01)}
    assert cfg["reassignment"]["fixed_line_median_days"] == 100
    assert cfg["recovery"]["appeal_days"] == 5


def test_real_data_windows_do_not_overlap(cfg):
    rd = cfg["real_data"]
    assert rd["train_end"] < rd["test_start"]
    assert rd["first_day"] == date(2022, 11, 2)


def test_network_mix_adds_to_one(cfg):
    assert sum(cfg["shared_addresses"]["network_mix"].values()) == pytest.approx(1.0)


def test_mix_that_does_not_add_up_is_refused(cfg):
    bad = copy.deepcopy(cfg)
    bad["shared_addresses"]["network_mix"]["other"] = 0.10
    with pytest.raises(ValueError, match="add up to 1"):
        check_config(bad)


def test_training_on_test_days_is_refused(cfg):
    bad = copy.deepcopy(cfg)
    bad["real_data"]["train_end"] = date(2026, 1, 1)
    with pytest.raises(ValueError, match="never tested on days it trained on"):
        check_config(bad)


def test_share_outside_zero_one_is_refused(cfg):
    bad = copy.deepcopy(cfg)
    bad["attackers"]["share_of_nonshared"] = 1.5
    with pytest.raises(ValueError):
        check_config(bad)


def test_shared_addresses_carrying_fewer_users_than_their_share_is_refused(cfg):
    bad = copy.deepcopy(cfg)
    bad["shared_addresses"]["share_of_users"] = 0.01
    with pytest.raises(ValueError, match="cannot be below"):
        check_config(bad)
