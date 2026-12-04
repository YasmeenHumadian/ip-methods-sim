# Run log: main simulation

One entry per run or check: date, what, settings, result. Newest at the bottom.

## 4 Dec 2026: set-up

- Branch `main-sim` made from `main` (commit c683403). The earlier prototype (`simulator/`, `app.py`, `run_mini_methods.py`, `run_log.md`, `assumptions.md`) is untouched.
- New code lives in `main_sim/` (world, methods, policies, scoring) and `realdata/` (episodes and real-data experiments). Settings in `config/main.yaml`; assumptions in `main_assumptions.md`.
- Existing tests: 51 pass here. `tests/test_app.py` needs Streamlit, which cannot be installed in the build workspace, so it was skipped here; it is expected to pass where Streamlit is installed.
- New tests: `tests/test_main_config.py`.
- Data available: 1,490 daily files, 2 Nov 2022 to 1 Dec 2026, one day missing (checked 3 Dec 2026). Episode build over all days took 4 min 17 s and gave 10,459,245 completed episodes across 2,486,848 addresses (first pass, gap tolerance 0; to be rebuilt in Step 1).

## 4 Dec 2026: Step 1, real data

- `data/fetch_data.py` checks or downloads the public lists. `realdata/episodes.py` builds abuse episodes at gap tolerances 0, 1 and 2 in one pass (about 2 minutes). One missing list day (2022) is carried forward from the day before.
- Result at tolerance 0 equals the first pass exactly: 10,459,245 completed episodes, 83,668 addresses still listed on the last day (2026-12-01). Tolerance 1: 6,540,361 episodes (median completed length 3 days). Tolerance 2: 5,509,135 (median 4). Full numbers in `data/derived/data_check.json`.
- Base table `data/derived/episodes_g1.npz` (30.0 MB) is committed. Tolerances 0 and 2 (38.9 and 26.8 MB) are rebuilt by `python realdata/build_tables.py` and not committed.
- Network type: `realdata/network_type.py` (keyword rules on organisation). Shares over all 2,508,784 addresses: home ISP 45.2%, cloud 33.4%, other 18.5%, mobile 2.9%. Hand check: see `main_assumptions.md`.
- Tests: 8 for the episode builder (hand-worked cases: tolerance, missing day, censoring), 4 for network type.
