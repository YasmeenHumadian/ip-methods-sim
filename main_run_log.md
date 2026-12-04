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

## Step 2b: E3 adaptive release rule, E4 /24 rule (4 Dec 2026)

E3 (`realdata/adaptive.py`, `figures_e3.py`; tables `E3_adaptive_vs_fixed.csv`, `E3_adaptive_table.csv`,
`E3_fixed_curve_on_test.csv`; figure `E3_adaptive_vs_fixed.png`). Trained on days up to the split date only,
tested on later days, two splits, detection delay 1 and 7.
- Result: the adaptive rule is about as good as one fixed N. Against the fixed-N curve at the same re-offence
  rate, over-blocked days change by -6% to +11% (about 0 to 3% on the main split, 5 to 10% on the earlier year).
  This is a weak result for "adapt per address", and the paper should say so.
- What the table learned: N grows with episodes so far (about 14 days for a first episode, 40 to 50 for a 4th or later,
  target 10%); the length of the last episode adds little and is noisy.
- Re-offence targets set on training years were missed on the test years by up to 2 points (earlier year, 5%
  target gave 5.6% to 7.3%): re-offence drifts between years.
- Variant 1 ("each key meets the target") was first; variant 2 ("cost balanced") was added because equal rates per key
  are not the cheapest way to reach an overall rate. Both are reported; neither was chosen by looking at the test years.
- Bug caught while testing: I had transposed the grouped tallies in variant 2 (the unit test failed); fixed before any result was kept.

E4 (`realdata/slash24.py`, table `E4_slash24.csv`; 4 hand-worked tests).
- Space ratio at N = 1 (block the /24 of every listed address): 102x in the test window, 130x after the first
  year, 141x over all days; paper: about 150x. At N = 10: 2.2x to 3.1x; at N = 15: 1.4x to 2.0x.
- New addresses whose /24 was already blocked the day before: 33 to 39% at N = 1, 10 to 11% at N = 10, 7 to 8% at N = 15.
- New addresses from /24s with no earlier listing: 27% (test window and after the first year); paper: 50.3%.
  Our lists start in Nov 2022 and hold the worst offenders only, so "never listed before" means "not in 3 years of
  these lists"; the all-days figure (32.5%) is inflated by day 0, when every listed address counts as new.

## Step 3: the simulated world (4 Dec 2026)

- `main_sim/world.py` (generator), `realdata/chains.py` (real histories by type), `main_sim/check_world.py`
  (checks, table `outputs/tables/world_checks.csv`), `tests/test_main_world.py` (10 tests).
- One world of 100,000 addresses x 365 days takes about 0.5 s and 330 MB. 20 seeds of generation is about 10 s,
  so generation will not be what limits the Step 5 runs; the detection and recovery loops will.
- Matches over seeds 1 to 5: shared addresses 1.6%, users on them 41.1% (exact by construction; 41.3% of innocent
  users mid-year), shared network mix exactly 82/14/4, attacker shares exactly 10% and 2%. Replayed attacker episodes:
  median 3.0 / 4.2 / 3.6 / 4.0 days (home / mobile / cloud / other) against real 3 / 4 / 4 / 4; 30+ day share and 30-day
  return share are a little lower than real (the one-year window cuts the histories).
- Flag: 13.9% of shared addresses have more than 78 users and the largest has 851 (our lognormal tail). Reported, not capped.
- Test strategy: counts and shares exact; every address's occupant spells tile the year around the attacker's stay with
  no overlap; spells on shared addresses carry the pool minus any attacker; attackers replay a hand-made history exactly;
  reassignment gaps follow the stated exponential (checked at medians 1, 1.5 and 100).

## Step 4: detection methods, recovery policies, scoring (4 Dec 2026)

- `main_sim/detectors.py`, `recovery.py`, `score.py`, `run.py`; tests `test_main_recovery.py` (15, hand-worked day by day),
  `test_main_score.py` (3, every metric by hand), `test_main_detectors.py`, `test_main_run.py` (orderings that must hold).
- Adaptive tables for the simulation: `python realdata/adaptive.py learn` writes `data/derived/adaptive_tables.npz`
  (cost-balanced, main split, D = 1, targets 5/10/20%).
- Grid: 5 methods (human, cross-check, logistic, Huang-style at two operating points) x 16 policy settings
  (none; fixed 1, 10, 30, 90; decay H 3, 10; probation with and without doubling; appeal at 10, 30, 60, 1.4%; adaptive 5, 10, 20%) = 80 settings per seed.
- Timing: one seed over the first 128-setting version (with the three /24 settings) took 21 s, so 20 seeds is well under the 3-hour limit; 20 seeds stay.
- Decision: the /24 rule is not in the simulated grid. In the first full run, N = 1 blocked 98% of all innocent users and
  N = 10 never triggered, because the simulated density (10% attackers) puts attackers in every /24. That is an artefact of
  the world, not a property of the rule, so the rule is reported on the real lists only (E4). The code path stays, tested,
  behind `detectors.slash24.simulate`.
- Caught while testing: my expected answer for the probation reset case was off by one day (the engine was right; the
  test now says why).
- Sanity from the first run (seed 1): no recovery blocks the most people; a 1-day expiry frees about 92-97% within 7 days but
  leaks the most abuse; human baseline precision 87.5% (target 90%), logistic 97.3% (target 97.4%).

## Step 5: the runs, tables and figures (4 Dec 2026)

- Main grid: 20 seeds x 5 methods x 16 policy settings, `python main_sim/experiments.py main`; one seed is about 7 s.
  Per-seed results are saved in `runs_main/main/` so the tables can be rebuilt without re-running.
  `main_sim/aggregate.py` builds E5/E6 (`E5_E6_summary.csv`, `E5_headline.csv`, `E6_paired_vs_none.csv`, `E5_paired_methods.csv`);
  intervals are t-intervals over the 20 worlds; comparisons between methods or policies are paired within a world.
- Results that shaped the write-up (all in `outputs/results_sheet.md`):
  - No recovery: the cross-check harms about 2.2 times as many user-days as the logistic method at similar recall, because it flags
    11.8% of shared addresses; 57% of its harm comes from false flags. For the logistic and Huang-style methods 85 to 98% of the harm
    comes from correct blocks on attacker addresses that an innocent person later shared or inherited, so precision does not measure it.
  - Recovery: a 1-day expiry takes innocent user-days to about 1% of the no-recovery figure and frees about 96% of blocked people within
    7 days, with about 5% more abuse days left unblocked (4,841 extra days on average); a 10-day expiry takes them to about 6%.
    An appeal route alone is slow unless almost everyone appeals: 30% appeal leaves about half the user-days (49% for the logistic method).
  - Adaptive (10% target) lands at about 14% of the no-recovery figure, between a 10-day and a 30-day fixed expiry.
- Concern raised while reading E6: early release looks cheap only because a caught attacker is re-blocked after 1 day. Added
  `detectors.redetect_delay_days` (base 1) and two E7 variants (7 and 39 days).
- E7 (one change at a time, 20 seeds, 8 policies x 5 methods each): shared-address share 0.008 and 0.032 (mean users per shared
  address kept constant, so the user share moves), attacker share 2% and 20%, shared attack rate, fixed-line median 30 and 300, shared-error
  multiplier 0.5 and 2, users sigma 0.6 and 1.4, re-detection 7 and 39 days. 14 variants x 20 seeds, finished.
- E7 findings (`results_sheet.md`): user-days scale with the attacker share (x0.26-0.72 at 2%, x1.32-1.91 at 20%), the shared-address share
  (x0.73-0.93 at 0.8%, x1.13-1.50 at 3.2%), the shared attack rate (x1.08-1.53 at 5% and 10%) and the shared-error multiplier (x0.78-1.00 at 0.5,
  x1.01-1.49 at 2). Recovery policies keep their large cut in every variant. Fixed-line median and users sigma leave user-days unchanged by
  construction (one person per ordinary address per day); fixed-line median does move users affected (x1.29-1.33 at 30 days, x0.91-0.92 at 300).
  Slower re-blocking leaves user-days savings intact but makes early release leak more abuse: a 1-day expiry (logistic) leaks +5% extra abuse
  days at a 1-day re-block, +22% at 7 days, +50% at 39 days; a 10-day expiry +2%, +11%, +35%. The base result "early release is cheap" holds
  only with fast re-blocking and is reported that way.
- E8 reuse check (`main_sim/check_reuse.py`): overshoots Ramanathan et al. (limit 9). E8 gap tolerance (`realdata/e8_gap.py`): the 30-day
  re-offence rate (7.0%) is the same at tolerance 0, 1 and 2; adaptive stays about level with fixed.

## Step 6: results explorer, explainers, README (4 Dec 2026)

- `app/build_app.py` reads the CSVs and writes one self-contained `app/index.html` (no install, no internet, light and dark,
  every chart also available as a table). Five tabs: cost of recovering early (real data), methods x policies (simulation),
  adaptive vs fixed, sensitivity and gap tolerance, sources and limits. Checked in headless Chromium (screenshots of tabs 1 to 3).
- `explainers/` (five short notes), new top-level `README.md`; the prototype README moved to `docs/prototype_readme.md`.
- `main_assumptions.md` updated with limits 8 to 13 and a list of deviations from the plan.
- A claim of mine in a draft ("about 4,000 keys") was wrong; the adaptive table has 96 cells. Corrected before commit.
