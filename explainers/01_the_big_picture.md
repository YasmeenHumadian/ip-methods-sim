# The big picture

**The problem.** Blocklists protect services from abusive IP addresses. But addresses are not people: a campus, an office or a
mobile network sits behind one address, and addresses change hands. When an address is blocked, innocent people behind it are
locked out, often long after the abuser has gone. Our review found 19 papers on detecting abusive addresses and on how
blocklists behave, and none that tests how to *recover* a wrongly blocked address. This simulation is the new evidence.

**Three layers.**

1. *The real lists* tell us how abuse really behaves: how long an address stays listed (median 3 days) and how often it returns
   (about half of released addresses come back within 30 days). They hold the worst offenders, so they say nothing direct about
   innocent people.
2. *The simulated world* supplies what the real lists cannot: innocent users, shared addresses, and who is harmed when. Its
   numbers come from the papers where a paper has one (1.6% shared addresses carrying 41.1% of users; how fast addresses change
   hands) and from our assumptions where none does. Attackers replay real listing histories.
3. *Detection methods and recovery policies* are then applied to that world, all scored by the same code.

**Experiments.**

| | Question | Runs on |
|---|---|---|
| E1 | How long do addresses stay abusive, and how often do they return? | real |
| E2 | What does each fixed release rule cost in days blocked and abuse let through? | real |
| E3 | Does a rule that learns from history beat the best fixed rule on days it never saw? | real |
| E4 | What does the /24 rule block, compared with what Likhomanov & Poliukh report? | real |
| E5 | How many innocent users does each detection method block with no recovery? | simulation |
| E6 | How do recovery policies change that? | simulation |
| E7 | Which assumptions move the answer most? | simulation |
| E8 | Do results survive other gap tolerances, and does the world match known figures? | both |

**What you can and cannot say.** You can say how methods compare *under these assumptions* and where the answer is robust to
changing them (E7). You cannot say how many real people are wrongly blocked, because the world's users are simulated.
