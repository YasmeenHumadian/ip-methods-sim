# Reading the results

**The metrics** (one scoring file, `main_sim/score.py`, scores every method and policy).

- *Innocent user-days blocked*: add up, over innocent people, the days their address was blocked. The headline, because it counts
  people, not addresses.
- *Innocent users affected*: people blocked on at least one day. A new occupant of an address is a new person.
- *Freed within 7 days*: of the blocked people, the share whose first block ended within 7 days while they were still on the address.
- *Abuse days left unblocked*: days an attacker abused an address that was not blocked; the price of recovering sooner.
- *Innocent addresses blocked*: addresses with no attacker that were blocked at some point.
- Precision and recall are reported (the papers use them) but are not the headline: a method can have high precision and still
  block thousands of people.

**Intervals.** Simulation results are means over 20 worlds with 95% t-intervals. Methods and policies are compared within the same
world (paired), so differences between them are tighter than the intervals on single numbers suggest.

**Two things to remember when you write.**

1. *Where the harm comes from.* With no recovery, a method that rarely flags innocent addresses still harms many innocent people:
   85 to 98% of the harm for the logistic and the two Huang-style methods (80% for the human baseline) comes from *correct* blocks on attackers' addresses that an
   innocent person later shared or inherited. For the cross-check, 57% comes from false flags on shared addresses. This is the
   point of the whole review: precision is not the right yardstick for people harmed.
2. *What depends on an assumption.* How little extra abuse early release lets through depends on how quickly a caught attacker is
   re-blocked; E7 varies that and the other main assumptions: for a 1-day expiry the extra abuse left unblocked is +5% with a 1-day re-block, +22% with 7 days and +50% with 39 days (logistic method), while the drop in innocent user-days stays large. The adaptive rule is roughly equal to a fixed rule on the real data;
   report it as such.

**What we do not claim.** Absolute numbers of innocent people (the world's users are simulated and our reuse overshoots
Ramanathan et al.'s maxima); anything about the /24 rule in the simulated world (left out on purpose); anything about traffic outside
the AbuseIPDB-based lists.
