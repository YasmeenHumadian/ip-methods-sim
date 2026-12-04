# Wrongly blocked IP addresses and reputation recovery: simulation

COMP516 Research Methods, University of Liverpool, Group 4. Companion to our scoping review
*Wrongly Blocked IP Addresses and Reputation Recovery: A Scoping Review*.

**Open `app/index.html` in any browser** (double-click it; no install, no internet). It lets you explore every result.
The numbers behind it are in `outputs/results_sheet.md`, and plain-language notes are in `explainers/`.

## What this answers

None of the 19 papers we kept tests how to *free* an IP address that was blocked wrongly. This project does, in two layers:

1. **Real data (E1 to E4, E8).** Four years of public daily abuse lists (about 6.3 million listing episodes). How long do
   addresses stay abusive, how often do they come back, what does each release rule cost, can a rule that learns from history
   beat a single fixed rule, and what does the /24 rule do?
2. **A simulated world (E5 to E8).** 100,000 addresses over 365 days with innocent users, shared addresses (campus, office, mobile
   gateway), reassignment and attackers who replay real listing histories. Five detection methods from the papers are combined with
   sixteen recovery settings, 20 simulated worlds each, scored by one file.

The simulation shows how methods behave **under stated assumptions**, not on real traffic. Every setting is in
`config/main.yaml`, tagged as from a paper, from the real data, or our own assumption; `main_assumptions.md` lists them with
their check status and the limits we state.

## The main findings (details and intervals in `outputs/results_sheet.md`)

- Recovering early has a price on real data: lifting a block after 1 quiet day sees 57% of released addresses listed again
  within 30 days; after 30 quiet days, 7%, at about 15 days blocked after each episode.
- A rule that learns per address (network type, earlier episodes, last episode length) is only about as good as one well-chosen
  fixed rule (between 5% worse and 11% better; roughly equal).
- With no recovery, a method with very few false alarms still harms many innocent users, because correct blocks outlive the
  attacker (the next person on the address, or the other users of a shared address).
- A 1-day expiry cuts innocent user-days to about 1% of the no-recovery figure and frees about 96% of blocked people within 7 days,
  at the price of about 5% more abuse days left unblocked; a 10-day expiry cuts them to about 6%. How cheap this is depends on how fast a
  caught attacker is re-blocked: for a 1-day expiry (logistic method) the extra abuse left unblocked is +5% if re-blocked after 1 day, +22% after 7 and
  +50% after 39 (E7).
- Our simulated address reuse overshoots Ramanathan et al.'s maxima (stated as a limit).

## Use it on your machine

```
git clone https://github.com/YasmeenHumadian/ip-methods-sim
cd ip-methods-sim
git checkout main-sim
```
Open `app/index.html`. Read `outputs/` (tables and figures) and `explainers/`. Nothing else is needed.

To re-run (optional; needs Python 3.11+ and `pip install numpy pandas scipy scikit-learn matplotlib pyyaml pytest`):

```
python -m pytest --ignore=tests/test_app.py           # all tests (the prototype's test_app.py needs Streamlit)
python data/fetch_data.py                             # about 1 GB download of the public lists
python realdata/build_tables.py                       # episodes at three gap tolerances (about 10 minutes)
python realdata/network_type.py                       # home ISP / mobile / cloud / other labels
python realdata/e1_e2.py && python realdata/figures_e1_e2.py
python realdata/adaptive.py && python realdata/figures_e3.py && python realdata/adaptive.py learn
python realdata/slash24.py && python realdata/e8_gap.py
python main_sim/check_world.py                        # the world against its targets
python main_sim/experiments.py main                   # 20 simulated worlds (about 5 minutes)
python main_sim/experiments.py sens                   # sensitivity runs (about 35 minutes; skips seeds already saved)
python main_sim/aggregate.py && python main_sim/figures_sim.py && python main_sim/check_reuse.py
python main_sim/results_sheet.py && python app/build_app.py
```
The per-world results of every run are saved in `runs_main/` so the summary tables can be rebuilt without re-running.

## Layout

```
app/index.html          the results explorer (built by app/build_app.py from outputs/tables)
explainers/             plain-language notes: the big picture, the world, methods and policies, reading the results
config/main.yaml        every setting, tagged (paper), (real data) or (assumption)
data/                   download script and derived tables (the 30 MB episode table is committed)
realdata/               E1 to E4 and E8 on the real lists, the release-rule engine, the adaptive rule, the /24 rule
main_sim/               the simulated world, detectors, recovery policies, scoring, run drivers, aggregation
outputs/tables, figures every table and figure; outputs/results_sheet.md is the one place numbers come from
runs_main/              raw per-world results (one file per seed)
tests/                  the tests (hand-worked cases for the rules, scoring and generator)
main_assumptions.md     what is from papers, from the data, and ours; the limits
main_run_log.md         what was done in order, what went wrong, what was decided and why
docs/prototype_readme.md   the earlier 2,000-address prototype (simulator/, app.py, assumptions.md, run_log.md), kept for transparency
```

## The earlier prototype

`simulator/`, `app.py`, `run_mini_methods.py` and `docs/prototype_readme.md` are the small 2,000-address prototype of two papers
(Lewis et al. 2020 and BlackEye). The main simulation does not depend on its code; it borrows three of its measured values
(cross-check recall and shared-address error, logistic recall and precision), which `main_assumptions.md` marks as prototype values.
