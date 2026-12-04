# Assumptions of the main simulation

Every value in `config/main.yaml` is listed here with where it comes from. Three kinds:

- **Paper**: taken from one of the 19 papers in the review. "Checked" means the number was found again in the paper's own text on 4 Dec 2026 while writing this file.
- **Real data**: measured from the public daily lists. Filled in by the scripts in `realdata/`.
- **Assumption**: our own choice. The article says so wherever it reports a result that depends on it.

## From papers

| Parameter | Value | Paper | Status |
|---|---|---|---|
| Shared addresses, share of active IPv4 | 1.6% | Hsu et al. 2026 (preprint) | Checked. Preprint, so flagged wherever used. |
| Share of client traffic they carry | 41.1% | Hsu et al. 2026 (preprint) | Checked. We use it as the share of users. |
| Network type of shared addresses | 82% home ISP, 14% cloud, 4% other | Hsu et al. 2026 (preprint) | Checked, with two caveats: the paper gives these as shares of shared *traffic*, not addresses, and Figure 7 gives cloud as 12% for IPv4 and 14% elsewhere. We apply them to addresses (an assumption); the 4% is what is left. |
| Most users seen behind one blocked address | 78 users, 44 days | Ramanathan et al. 2020 | Checked. Used as a check on our tail, not a cap. |
| Fixed-line address change, median | 100 days | Padmanabhan et al. 2020 (DynamIPs), ARIN fixed lines | Checked. The paper says this nears its own measurement period, so the true median may be longer; E7 tries 30 and 300. |
| Mobile address change, median | about 1 day | Padmanabhan et al. 2020 | Checked ("medians very near one day"). |
| Fast fixed ISPs | 1 day (DTAG), 1.5 days (Proximus) | Padmanabhan et al. 2020 | Checked. |
| Human agent | recall 0.25, precision 0.90 | Jeon & Tak 2022 (BlackEye), Table 4 | Checked (0.251 and 0.898 in the paper). |
| Days to blacklist | 66.2 human, 39.4 system | Jeon & Tak 2022 | Checked. |
| Combined databases flag | 82% of attackers | Lewis et al. 2020 | Checked. Single databases flag 13, 16, 46, 73%. |
| Cross-check ML accuracy | 62% without, 76% with geolocation | Lewis et al. 2020 | Checked. A sanity target, not a setting. |
| /24 rule, N values | 1, 10, 15 | Likhomanov & Poliukh 2020 | N=1 checked ("150 times bigger than real blacklist"); N=10 and N=15 appear in the paper's table of rules. |
| New listings from never-listed /24s | 50.3% | Likhomanov & Poliukh 2020 | Checked. Compared with our real-data E4. |
| Huang-style detector | catches 94.56% of attackers at 0.1% false alarms; 99.85% at 1% | Huang et al. 2023 | Checked. We use only these two rates, because the paper's own F1 score does not match its precision and recall. |
| Unblocking time after a request | at most 5 days | Sommese et al. 2025 | Checked ("within a maximum of five days"). |
| Removal time from lists | about 10 days (AlienVault), about 1 day (FireHOL); 40% of removed IPs re-listed by the same list | Feal et al. 2021 | Checked. Our 1 and 10 day expiries echo these; the 30 and 90 are ours. |

## Real data (measured, not assumed)

| What | Value | Where from |
|---|---|---|
| Daily lists | 1,490 days, 2 Nov 2022 to 1 Dec 2026, one day missing | public AbuseIPDB-based daily lists (borestad/blocklist-abuseipdb) |
| Network type of each address | home ISP, mobile, cloud or other | country, ASN and organisation in the same repo, classified by organisation keywords. Hand check on 300 random addresses (judged by Claude from general knowledge, `outputs/tables/network_type_hand_check.csv`): rules disagreed on 15.8% of the 273 judged cases, 23.3% if all 27 unsure cases are counted as wrong. Most misses are small foreign ISPs and hosting firms labelled "other". |
| How long attackers stay and when they return | resampled from real episodes by network type | `data/derived/` |

## Our assumptions

| Parameter | Value | Why |
|---|---|---|
| Addresses, days, seeds | 100,000; 365; 20 | Run time and statistical power. Seeds can drop to 10 if timing needs it; the log will say. |
| Attackers among non-shared addresses | 10% (E7: 2%, 20%) | Statistical power, not realism. |
| Attack rate on shared addresses | 2% (E7: 5%, 10%) | No kept paper measures it. |
| Detector error on shared addresses | starts from 11.8% for the cross-check, from our own earlier prototype run; E7 uses half and double | Papers report error on ordinary addresses only. |
| Cross-check and logistic detector settings | from our prototype run: cross-check catches 86%, logistic catches 85.3% at precision 97.4% | The papers do not give enough to set these; weights and threshold in Lewis are not stated. |
| False alarms of the cross-check on ordinary addresses | 2% | Lewis did not measure it. |
| How users are spread across shared addresses | heavy-tailed, shaped to match the 41.1% | The papers give the share, not the shape. |
| Gap tolerance | 1 day (checked at 0 and 2) | A missing day in a list may be a gap in the data, not a release. |
| Decay and probation policies, adaptive policy | our own designs | None of the 19 papers tests a recovery rule; that is the gap this simulation fills. |
| Fixed expiries 30 and 90 days | our choice | Spread beyond the 1 and 10 days seen in Feal et al. |
| Return window | 30 days | Our choice. The test window ends a month before the last list, so returns within 30 days can still be seen. |
| Detection delay D (days from the start of abuse to the block) | 1 (E2 and E3 also 7 and 39) | The lists are daily; no paper gives D for this setting. 39 is about BlackEye's 39.4 days for its system. |
| Release rules used in E2 and E3 | family A: block N days after the block starts, renewed by each new listing; family B: block while listed plus N quiet days | Our definitions of two simple rules. Over-blocked days are days blocked while the address is not on the list, an upper bound on harm to an innocent user. |
| Re-offence after release | listed again within 30 days of the release; only releases with 30 days of later data count | Our definition. A larger N also absorbs early returners into the same block, so they stop counting as re-offences; the fixed and adaptive rules are scored the same way. |
| Adaptive policy: key | network type x episodes so far (capped at 4) x length of the episode that just ended (1, 2, 3-4, 5-9, 10-19, 20+ days) | Our design. Everything in the key is known when the episode ends. |
| Adaptive policy: how N is learned | variant 1: smallest N for which each key's training re-offence rate meets the target (5/10/20%); variant 2 ("cost balanced"): the N per key that minimises over-blocked days while the overall training rate equals the target (multiplier found on training data only) | Our design. Variant 2 was added after variant 1 gave almost no gain over a single fixed N; both are reported, in both splits. |
| Adaptive policy: small keys | a key with fewer than 300 training releases borrows the answer of a coarser key (type x episodes, then type, then all) | Our choice to stop noisy keys; 300 was not tuned. |
| Adaptive policy: N grid | 0 to 30 by 1, 32 to 60 by 2, 65 to 120 by 5, 130 to 365 by 15, and 365 | Our choice for run time. |
| Adaptive policy: training and test years | train 2 Nov 2022 to 1 Dec 2025, test 2 Dec 2025 to 1 Nov 2026; repeat: train to 1 Dec 2024, test 2 Dec 2024 to 1 Dec 2025 | Our design; the second split shows the result is not one lucky year. Training never uses a day after its end (a test in `tests/test_realdata_adaptive.py` changes the future and checks the table does not move). |
| Type mix of non-shared addresses | 45.2% home ISP, 2.9% mobile, 33.4% cloud, 18.5% other | Real data: the type mix of the 2.5 million addresses in the real lists' network file. Those are addresses that were abusive at some point, not a census of innocent users, so cloud and other are probably over-represented. Assumption. |
| Users on a non-shared address | one person at a time, a new person at each reassignment | Our simplification. |
| Time between reassignments | exponential, with the stated median, in whole days: a new occupant arrives on a given day with chance 1 - 0.5^(1/median) | Padmanabhan et al. give medians, not the shape; exponential is our assumption. Fixed lines 100 days, mobile 1 day. |
| "Fast" home ISPs | 10% of home-ISP addresses, median 1.5 days | The paper names two fast ISPs (Proximus 1.5 days, DTAG 1 day), not their share. The 10% is ours. |
| Cloud and other addresses' reassignment | fixed-line median, 100 days | No kept paper measures them. |
| Users on a shared address | a pool that stays the same all year (no churn) | Our simplification. |
| Users per shared address | lognormal, sigma 1.0, at least 2, centre solved so the total is exactly 41.1% of users (E7: sigma 0.6 and 1.4) | The shape is ours. With a mean of about 43 users per shared address, 14% of shared addresses end up with more than 78 users and the largest has several hundred; Ramanathan's 78 is a different measurement (legitimate users seen on listed addresses), so this is not a contradiction, but it is a heavy tail and we say so. |
| Attacker on a non-shared address | the occupant from the first to the last day of the real history we replay; innocent occupants before and after | Our design: the abuse days come from real data, the rest of the timeline is ours. |
| Attacker on a shared address | one of the pool, abusing on the days of the replayed history | Our design. |
| Which real history an attacker replays | one real address of the same network type, drawn uniformly over addresses, starting on a random day of the year; days past the end of the year are dropped | Our design. Starting at the real first listing means longer histories are cut by the year, so simulated attackers come back slightly less often than real ones (checked in `world_checks.csv`). |
| One look per address | each address is scored once: an attacker is caught or missed for the whole year; an innocent address is wrongly flagged or not, on a uniformly random day | Our simplification. The papers report one error rate per method, not one per day; a daily 0.1% false-positive rate would flag a third of all addresses in a year. |
| Detection delay | caught attackers are blocked after an exponential delay counted from their first abuse day, mean 66.2 days for the human baseline and 39.4 for every automatic method; the shape is ours | Jeon & Tak give the means (66.2 and 39.4), not the shape. Applying 39.4 to the cross-check and the Huang-style stand-in is our assumption: their papers report no delay. A delay longer than an attacker's stay leaves a stale block, which is realistic. |
| Re-blocking a caught attacker | blocked again after 1 day of abuse while unblocked | Our assumption (the lists are daily; same base value as the real-data replay). |
| False flags of the human baseline and the logistic method | false flags = caught attackers x (1 - precision) / precision, so precision stays 90% and 97.4% whatever the attacker share | Our way of using a reported precision. The Huang-style stand-in uses the reported false-positive rates directly. |
| Shared-address error | cross-check 11.8% and logistic 0.5% (prototype run values); human baseline and Huang-style stand-in use their ordinary rate; all multiplied by the shared-error multiplier (1.0; E7 0.5 and 2.0) | The papers give no error rates for shared addresses. The two prototype values come from our earlier mini simulation, not from a paper. |
| Cross-check and logistic recall | 86% and 85.3%, the prototype run values (the paper's 82% for Lewis is kept as a cross-reference in the config) | Follows the plan: these methods are re-implementations, anchored to the numbers our prototype reached. |
| What "no recovery" means | a block, once placed, is never lifted (the plan said "block stays until the attacker is gone", which for a false flag means never, and a rule that lifted blocks when the attacker leaves would be a recovery rule) | Our reading. It makes E5's no-recovery numbers the worst case. |
| Fixed expiry (1, 10, 30, 90 days) | from the day the block is placed, restarted by each new abuse episode while blocked | Our definition (family A of the real-data replay). A unit still abusing after expiry is blocked again after a day. |
| Decay | strength 1, halves every H quiet days (H = 3, 10), reset by any abuse, released below 0.1 (the 10th quiet day for H = 3, the 34th for H = 10) | Our design, from the plan. |
| Probation | block while abusive plus 10 quiet days; then 14 days in which one abusive day re-blocks at once; doubling on or off: each violation doubles the quiet days (cap 365), a clean 14 days resets them | Our design, from the plan. The 10 quiet days echo AlienVault's removal time in Feal et al. |
| Appeal | each newly blocked innocent person (on the day of the block, or on arriving at a blocked address) appeals with chance 10%, 30%, 60% or 1.4%; the appeal is decided exactly 5 days later and succeeds only if the address has had no abuse for those 5 days; no automatic release | The 5-day decision time is from Sommese et al. (they say at most 5 days; we use exactly 5). The rates are our assumptions; 1.4% is Sommese's real unblocking rate (pessimistic case). |
| Adaptive policy inside the simulation | the cost-balanced table learned on the real data (train to 1 Dec 2025, detection delay 1 day) for targets 5%, 10%, 20%; a flag with no abuse behind it uses the table's all-addresses N | Our design. Both variants were reported in E3; the cost-balanced one is used here because it spends the fewest blocking days for a given overall rate. |
| /24 rule in the simulation | left out of the simulated grid (it stays in the real-data results, E4) | In a 100,000-address world with 10% attackers every /24 holds attackers, so N = 1 blocks the whole world and N = 10 never triggers. The code exists and is tested (`detectors.slash24.simulate` in the config) but would report an artefact of the simulated density. |
| /24 rule measures (E4) | space ratio = 256 x /24-days with at least N listed addresses / listed address-days; "already blocked" = the /24 had at least N listed addresses the day before a new address's first listing | Our way of measuring the two quantities Likhomanov & Poliukh report. Counts address space, not users. |

## Limits we state in the paper

1. The real list holds the worst offenders, so it under-represents innocent shared addresses. It shows how abuse persists, not who was wrongly blocked.
2. Users, shared addresses and detector error on shared addresses are simulated.
3. Methods are re-implementations from the papers' descriptions, simplified, not the authors' code.
4. One data family (AbuseIPDB-based). FireHOL and ipsum are single snapshots, used only as cross-checks.
5. The 10% attacker share is for statistical power, not realism.
6. Hsu et al. 2026 is a preprint.
7. Our earlier prototype is kept in this repo for transparency (see README); the main simulation does not depend on its code.
8. The cheapness of early release (E6) depends on how fast a caught attacker is re-blocked. Our base value is 1 day (the lists are daily); E7 re-runs with 7 and 39 days.
9. Our simulated address reuse overshoots Ramanathan et al. 2020: 14% of shared addresses carry more than 78 users and the most crowded blocked address has 244 innocent people on it, and single blocks last up to a year with no recovery (`E8_reuse_check.csv`). Their figures are maxima over 151 real lists, so this is a difference of scale, not a test; absolute counts of people should not be quoted as real.
10. The /24 rule is measured on the real lists only (E4). In the simulated world it is left out, because 10% attackers puts attackers in every /24.
11. A rule that learns per address (adaptive) was no better than one well-chosen fixed rule on the real data (E3: between 5% worse and 11% better, depending on split and target). We report that result as it is. Re-offence targets were missed by up to about 2 points on test years.
12. "No recovery" is read as a block that is never lifted, the worst case; a policy that lifted blocks once the attacker left would already be a recovery rule.
13. The 365-day window cuts attackers' replayed histories, so simulated attackers return slightly less often than real ones (`world_checks.csv`).

## Deviations from the plan (stated so nobody finds them later)

- Adaptive policy: a key with fewer than 300 training releases borrows a coarser key's answer (plan: 500, groups 0, 1 to 3, 4 or more). The key is network type x episodes so far (1 to 4) x last episode length (six buckets) = 96 cells. The 300 was our choice and was not tuned; nothing was tuned on the test years.
- /24 rule left out of the simulated grid (see limit 10); present in E4.
- Re-detection delay of 1 day is a base assumption we added after noticing early release looked cheap; E7 tests 7 and 39 days.
- Seeds stayed at 20; the full grid takes about 5 minutes.
