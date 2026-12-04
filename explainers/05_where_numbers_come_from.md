# Where every number comes from

Three kinds, always kept apart.

1. **From the papers** (tagged `(paper: ...)` in `config/main.yaml`): shared addresses 1.6% / 41.1% of users and their network mix
   (Hsu et al. 2026); reassignment medians (Padmanabhan et al. 2020); human-agent recall, precision and delays (Jeon & Tak 2022);
   Huang-style error rates (Huang et al. 2023); 5-day appeal decision (Sommese et al. 2025); /24 rule N values and comparison figures
   (Likhomanov & Poliukh 2020). Where our reading of a paper differs from the obvious one it is noted (for example Hsu's 82% and
   14% are shares of shared traffic; we apply them to addresses, flagged as an assumption).
2. **From the real data** (tagged `(real data)`): episode lengths, return behaviour, network types, the /24 measurements.
3. **Ours** (tagged `(assumption)` or `(our design)`): attacker shares, how each detector is scored, the recovery policies, the
   adaptive table's design, the reassignment shape, pool-size shape, and the rest listed in `main_assumptions.md`.

`main_assumptions.md` lists each with why. `main_run_log.md` records, in order, what was done, what failed, and what was decided.
Every number in `outputs/results_sheet.md` is read from a table by a script (`main_sim/results_sheet.py`), never typed by hand.
