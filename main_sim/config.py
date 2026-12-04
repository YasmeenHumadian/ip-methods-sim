"""Load and check the main simulation settings (config/main.yaml)."""

from datetime import date
from pathlib import Path

import yaml

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "config" / "main.yaml"


def load_config(path=DEFAULT_PATH):
    """Read the YAML file, check it, and return it as a dict."""
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    return check_config(cfg)


def _need_share(value, name):
    if not isinstance(value, (int, float)) or not 0 <= value <= 1:
        raise ValueError(f"{name} must be a number between 0 and 1, got {value!r}")


def check_config(cfg):
    """Raise ValueError if any setting is out of range. Returns cfg if all is well."""
    run = cfg["run"]
    if run["n_seeds"] < 1:
        raise ValueError("run.n_seeds must be at least 1")

    rd = cfg["real_data"]
    first, train_end = rd["first_day"], rd["train_end"]
    test_start, test_end = rd["test_start"], rd["test_end"]
    for name, value in (("first_day", first), ("train_end", train_end),
                        ("test_start", test_start), ("test_end", test_end)):
        if not isinstance(value, date):
            raise ValueError(f"real_data.{name} must be a date, got {value!r}")
    if not first < train_end < test_start <= test_end:
        raise ValueError("real_data dates must run first_day < train_end < test_start <= test_end "
                         "so the adaptive policy is never tested on days it trained on")
    ss = rd["second_split"]
    for name in ("train_end", "test_start", "test_end"):
        if not isinstance(ss[name], date):
            raise ValueError(f"real_data.second_split.{name} must be a date, got {ss[name]!r}")
    if not first < ss["train_end"] < ss["test_start"] <= ss["test_end"]:
        raise ValueError("real_data.second_split dates must run first_day < train_end < test_start <= test_end")
    sa, ra = cfg["shared_addresses"], cfg["reassignment"]
    if sa["users_sigma"] <= 0:
        raise ValueError("shared_addresses.users_sigma must be above 0")
    if not 0 <= ra["fast_isp_share_of_home_isp"] <= 1:
        raise ValueError("reassignment.fast_isp_share_of_home_isp must be between 0 and 1")
    if rd["gap_tolerance_base"] < 0 or any(g < 0 for g in rd["gap_tolerance_check"]):
        raise ValueError("real_data gap tolerances must be 0 or more")

    w = cfg["world"]
    if w["n_addresses"] < 1000:
        raise ValueError("world.n_addresses must be at least 1000")
    if w["days"] < 30:
        raise ValueError("world.days must be at least 30")

    sh = cfg["shared_addresses"]
    _need_share(sh["share_of_addresses"], "shared_addresses.share_of_addresses")
    _need_share(sh["share_of_users"], "shared_addresses.share_of_users")
    if sh["share_of_users"] < sh["share_of_addresses"]:
        raise ValueError("shared addresses carry more users per address than others, "
                         "so share_of_users cannot be below share_of_addresses")
    mix = sh["network_mix"]
    for key, value in mix.items():
        _need_share(value, f"shared_addresses.network_mix.{key}")
    if abs(sum(mix.values()) - 1.0) > 1e-9:
        raise ValueError(f"shared_addresses.network_mix must add up to 1, got {sum(mix.values())}")

    for key in ("fixed_line_median_days", "mobile_median_days", "fast_isp_median_days"):
        if cfg["reassignment"][key] <= 0:
            raise ValueError(f"reassignment.{key} must be above 0")

    at = cfg["attackers"]
    _need_share(at["share_of_nonshared"], "attackers.share_of_nonshared")
    _need_share(at["shared_attack_rate"], "attackers.shared_attack_rate")

    det = cfg["detectors"]
    human = det["human"]
    _need_share(human["recall"], "detectors.human.recall")
    _need_share(human["precision"], "detectors.human.precision")
    for point in det["huang_style"]["operating_points"]:
        _need_share(point["tpr"], "huang tpr")
        _need_share(point["fpr"], "huang fpr")
    if det["shared_error_multiplier"] <= 0:
        raise ValueError("detectors.shared_error_multiplier must be above 0")

    rec = cfg["recovery"]
    if any(d < 1 for d in rec["fixed_expiry_days"]):
        raise ValueError("recovery.fixed_expiry_days must all be 1 or more")
    for target in rec["adaptive"]["reoffence_targets"]:
        _need_share(target, "recovery.adaptive.reoffence_targets")

    return cfg
