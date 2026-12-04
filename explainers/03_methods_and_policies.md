# Methods and recovery policies

## Detection methods (who gets blocked)

Each address is scored once. An attacker is either caught or missed for the whole year; an innocent address is either wrongly
flagged (on a random day) or not. A caught attacker is blocked after a delay (counted from its first abuse day) averaging 66.2 days
for the human baseline and 39.4 days for automatic methods (Jeon & Tak 2022). Shared addresses get a higher false-flag rate where we
have one (a multiplier tested in E7).

| Method | Settings | Source |
|---|---|---|
| Human agents | catch 25%, 90% of blocks right | BlackEye (Jeon & Tak 2022) |
| Cross-check | catch 86%, wrongly flag 2% of ordinary and 11.8% of shared addresses | Lewis et al. 2020 idea; the numbers are from our earlier prototype run |
| Logistic, cleansed labels | catch 85.3%, 97.4% of blocks right, wrongly flag 0.5% of shared addresses | BlackEye idea; numbers from our prototype run |
| Huang-style, two settings | catch 94.56% at 0.1% false alarms, or 99.85% at 1% | Huang et al. 2023 reported rates; we do not retrain it, we use a stand-in with those error rates |

The /24 rule (block the whole /24 once N of its addresses are listed; Likhomanov & Poliukh 2020) is measured on the real lists (E4)
and is **not** in the simulated grid: with 10% of simulated addresses attackers, every /24 contains attackers and the rule would
block the whole world, which reflects the simulated density, not the rule.

## Recovery policies (when a block ends)

All policies see the same detector output. A caught attacker that abuses again while unblocked is re-blocked after 1 day (our
assumption; E7 tries 7 and 39).

| Policy | Rule |
|---|---|
| No recovery | a block, once placed, is never lifted (our reading; it is the worst case) |
| Fixed expiry 1, 10, 30, 90 days | block lasts N days from the day it was placed; a new abuse episode while blocked restarts the clock |
| Decay (half-life 3 or 10 days) | strength starts at 1, halves every H quiet days, any abuse resets it; released below 0.1 |
| Probation (flat, or doubling) | block while abusive plus 10 quiet days; then 14 days in which one abusive day re-blocks at once; doubling doubles the quiet days after each violation |
| Appeal (1.4%, 10%, 30%, 60%) | each newly blocked innocent person appeals with that chance; decided 5 days later (Sommese et al. 2025); granted only if the address was quiet for those 5 days |
| Adaptive (5%, 10%, 20% target) | block lasts while abusive plus N quiet days, N looked up from a table learned on the real data (network type, episodes so far, last episode length) |

Decay, probation, the appeal rates and the adaptive table are our designs. The 5-day appeal time, the 10-day quiet period (echoing
AlienVault's removal time) and the 1-day expiry (echoing FireHOL) come from Sommese et al. 2025 and Feal et al. 2021.
