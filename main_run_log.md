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

## Step 2a: E1 and E2 on the real data (4 Dec 2026)

- `realdata/e1_e2.py` writes `outputs/tables/E1_profile.csv` and `E2_release_curves.csv` (203 rows);
  `realdata/figures_e1_e2.py` draws `outputs/figures/E1_profile.png` and `E2_cost_of_recovering_early.png`.
- Data: gap tolerance 1, 6,540,361 episodes, window ends day 1460 (1 Nov 2026), list data ends day 1490.
- Checked: the release-rule engine matches a slow day-by-day simulation on 80 random cases
  (`tests/test_realdata_release_rules_bruteforce.py`). The first version of my slow reference had a bug
  (it re-detected an already-blocked address); fixed in the reference, the engine was right.
- First readings (all network types, detection delay 1 day): 30 quiet days (family B) leaves 7.0% of released
  addresses listed again within 30 days, costs 14.6 over-blocked days per episode. A 1-day rule leaves 57%.
  Median episode 3 days, 90th percentile 20 days, 6.7% last 30 days or more.
- Reading note: the return curve is 0 at x = 0 and x = 1 because a one-day gap is merged into the episode
  (gap tolerance 1); it is not a finding.
- Over-blocked days are days blocked while the address is not listed, so they are an upper bound on harm to a
  real innocent user: the list holds worst offenders, not innocent users.
