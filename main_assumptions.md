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

## Limits we state in the paper

1. The real list holds the worst offenders, so it under-represents innocent shared addresses. It shows how abuse persists, not who was wrongly blocked.
2. Users, shared addresses and detector error on shared addresses are simulated.
3. Methods are re-implementations from the papers' descriptions, simplified, not the authors' code.
4. One data family (AbuseIPDB-based). FireHOL and ipsum are single snapshots, used only as cross-checks.
5. The 10% attacker share is for statistical power, not realism.
6. Hsu et al. 2026 is a preprint.
7. Our earlier prototype is kept in this repo for transparency (see README); the main simulation does not depend on its code.
