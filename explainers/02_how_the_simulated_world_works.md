# How the simulated world works

A world has 100,000 addresses and runs for 365 days. A fresh world is drawn for each of 20 seeds, and every method and policy is
tried on the same worlds, so comparisons are fair.

**Shared and ordinary addresses.** 1.6% of addresses (1,600) are shared: they carry 41.1% of all users (Hsu et al. 2026, a
preprint). Their network types are 82% home ISP, 14% cloud, 4% other. Users per shared address are heavy-tailed (some have
hundreds), averaging about 43; the shape is our assumption. Every other address has one person at a time.

**Reassignment.** An ordinary address changes hands at random. Fixed lines: median 100 days; mobile: 1 day; a tenth of home-ISP
addresses are "fast" (1.5 days) (Padmanabhan et al. 2020 give the medians; the shape and the 10% are ours). Each new occupant is a
new person, which matters for how many people a long block touches. A shared address keeps its users all year.

**Attackers.** 10% of ordinary addresses and 2% of shared addresses host an attacker (our assumptions; chosen so there is enough
to measure, not to be realistic). Each attacker replays the full listing history of a real address of the same network type,
starting on a random day. How long attackers stay, and when they come back, are therefore real. On an ordinary address the
attacker is the occupant from its first to its last abuse day; innocent people come before and after. On a shared address the
attacker is one user among many.

**Who is harmed.** An innocent person is harmed on every day their address is blocked, whether they share it with an attacker
now or inherit it after the attacker left.

**Checks.** `outputs/tables/world_checks.csv` compares the generated worlds with their targets: the shared shares and network
mix match exactly, attacker shares match exactly, and replayed attackers' episode lengths match the real ones (median 3 to 4 days).
Two honest flags: 13.9% of shared addresses have more than 78 users (Ramanathan's maximum, a different measurement), and simulated
attackers come back slightly less often than real ones because a one-year window cuts their histories.
