# Run log: main simulation

One entry per run or check: date, what, settings, result. Newest at the bottom.

## 4 Dec 2026: set-up

- Branch `main-sim` made from `main` (commit c683403). The earlier prototype (`simulator/`, `app.py`, `run_mini_methods.py`, `run_log.md`, `assumptions.md`) is untouched.
- New code lives in `main_sim/` (world, methods, policies, scoring) and `realdata/` (episodes and real-data experiments). Settings in `config/main.yaml`; assumptions in `main_assumptions.md`.
- Existing tests: 51 pass here. `tests/test_app.py` needs Streamlit, which cannot be installed in the build workspace, so it was skipped here; it is expected to pass where Streamlit is installed.
- New tests: `tests/test_main_config.py`.
- Data available: 1,490 daily files, 2 Nov 2022 to 1 Dec 2026, one day missing (checked 3 Dec 2026). Episode build over all days took 4 min 17 s and gave 10,459,245 completed episodes across 2,486,848 addresses (first pass, gap tolerance 0; to be rebuilt in Step 1).
