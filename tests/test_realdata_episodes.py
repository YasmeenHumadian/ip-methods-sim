import datetime as dt

import numpy as np
import pytest

from realdata.episodes import build_episodes, ip_to_int, load_episodes, save_episodes

A, B, C = "10.0.0.1", "10.0.0.2", "10.0.0.3"


def make_db(tmp_path, days):
    """days: list of address lists, or None for a missing file. Day 0 is 2024-01-01."""
    first = dt.date(2024, 1, 1)
    for k, ips in enumerate(days):
        if ips is None:
            continue
        d = first + dt.timedelta(days=k)
        folder = tmp_path / d.isoformat()
        folder.mkdir()
        (folder / f"{d.isoformat()}.ipv4").write_text("#\n# header\n" + "".join(f"{ip}\n" for ip in ips))
    return tmp_path


DAYS = [[A, B], [A, B], [A], [C], [A, C], [A], None, [A]]


def rows(table, ip):
    keep = table["ip"] == ip_to_int(ip)
    return [(int(s), int(e), int(i), int(g), bool(c)) for s, e, i, g, c in zip(
        table["start"][keep], table["end"][keep], table["idx"][keep],
        table["gap_before"][keep], table["censored"][keep])]


def test_ip_to_int():
    assert ip_to_int("0.0.0.1") == 1
    assert ip_to_int("1.0.0.0") == 1 << 24


def test_no_tolerance_splits_on_every_absent_day(tmp_path):
    result, info = build_episodes(make_db(tmp_path, DAYS), gaps=(0,))
    t = result[0]
    assert rows(t, A) == [(0, 2, 1, -1, False), (4, 7, 2, 1, True)]   # day 6 carried forward
    assert rows(t, B) == [(0, 1, 1, -1, False)]
    assert rows(t, C) == [(3, 4, 1, -1, False)]
    assert info["carried_forward"] == ["2024-01-07"]
    assert info["n_days"] == 8


def test_tolerance_one_joins_a_one_day_gap(tmp_path):
    result, _ = build_episodes(make_db(tmp_path, DAYS), gaps=(1,))
    assert rows(result[1], A) == [(0, 7, 1, -1, True)]


def test_censoring_depends_on_the_tolerance(tmp_path):
    result, _ = build_episodes(make_db(tmp_path, DAYS), gaps=(2, 3))
    assert rows(result[2], C) == [(3, 4, 1, -1, False)]   # three days away, more than 2
    assert rows(result[3], C) == [(3, 4, 1, -1, True)]    # three days away, could still be a gap of 3


def test_total_listed_days_do_not_depend_on_tolerance_when_nothing_is_joined(tmp_path):
    result, _ = build_episodes(make_db(tmp_path, [[A], [A], [], [A]]), gaps=(0, 1))
    assert rows(result[0], A) == [(0, 1, 1, -1, False), (3, 3, 2, 1, True)]
    assert rows(result[1], A) == [(0, 3, 1, -1, True)]


def test_output_is_sorted_and_compact(tmp_path):
    result, _ = build_episodes(make_db(tmp_path, DAYS), gaps=(0,))
    t = result[0]
    key = list(zip(t["ip"].tolist(), t["start"].tolist()))
    assert key == sorted(key)
    assert t["ip"].dtype == np.uint32 and t["start"].dtype == np.uint16


def test_save_and_load_round_trip(tmp_path):
    db = tmp_path / "db"
    db.mkdir()
    result, info = build_episodes(make_db(db, DAYS), gaps=(0,))
    save_episodes(tmp_path / "e.npz", result[0], info)
    table, loaded = load_episodes(tmp_path / "e.npz")
    assert loaded["first"] == "2024-01-01"
    for name in table:
        assert np.array_equal(table[name], result[0][name])


def test_empty_folder_is_refused(tmp_path):
    with pytest.raises(ValueError, match="no daily lists"):
        build_episodes(tmp_path)
