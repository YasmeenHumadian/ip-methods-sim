"""Hand check of the network type labels.

300 addresses were drawn at random from the cumulative list (seed 20261204). For each distinct
organisation in the draw, the label the keyword rules give was compared with a label Claude worked out
by hand from what it knows about the organisation. This is a judgement made from general knowledge, not a
lookup against an outside register, and it can be wrong too. Organisations that are both fixed-line and mobile
operators, or whose business could not be told from the name, are marked "unsure".

Run:   python realdata/check_network_type.py   (writes outputs/tables/network_type_hand_check.csv)
"""

import csv
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from realdata.network_type import TYPES, classify, read_cumulative  # noqa: E402

SEED, N = 20261204, 300

# ASN -> the label Claude judged right, where it differs from the keyword rules
WRONG = {
    "AS4788": "home_isp", "AS210644": "cloud", "AS4760": "home_isp", "AS4713": "home_isp",
    "AS27747": "home_isp", "AS28218": "home_isp", "AS270439": "cloud", "AS32097": "cloud",
    "AS9930": "home_isp", "AS198610": "cloud", "AS63859": "home_isp", "AS135917": "cloud",
    "AS4694": "cloud", "AS138890": "home_isp", "AS135761": "home_isp", "AS14593": "home_isp",
    "AS37153": "cloud", "AS205219": "home_isp", "AS46606": "cloud", "AS44034": "mobile",
    "AS150436": "cloud", "AS8452": "home_isp", "AS8732": "home_isp", "AS10013": "home_isp",
    "AS50648": "home_isp", "AS23688": "home_isp", "AS23724": "cloud", "AS23201": "mobile",
    "AS60077": "cloud", "AS48090": "cloud", "AS9919": "home_isp", "AS7679": "home_isp",
    "AS202448": "cloud", "AS2518": "home_isp", "AS19318": "cloud", "AS197937": "cloud",
    "AS42007": "cloud",
}
UNSURE = {
    "-", "AS56041", "AS9808", "AS271951", "AS21570", "AS29405", "AS52780", "AS41575", "AS3255",
    "AS209847", "AS399629", "AS29182", "AS203380", "AS209132", "AS57354", "AS207416", "AS141004",
    "AS135735", "AS979", "AS3209", "AS54801", "AS8220", "AS8866", "AS37457", "AS52398",
}


def main():
    src = ROOT / "data" / "raw" / "blocklist-abuseipdb" / "abuseipdb-s100-all.ipv4.gz"
    rows = [(a, o) for _ip, _cc, a, o in read_cumulative(src)]
    sample = random.Random(SEED).sample(rows, N)
    counts = Counter(sample)
    out = ROOT / "outputs" / "tables" / "network_type_hand_check.csv"
    right = wrong = unsure = 0
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["addresses_in_sample", "asn", "organisation", "rule_label", "hand_label"])
        for (asn, org), n in sorted(counts.items(), key=lambda kv: -kv[1]):
            rule = TYPES[classify(org)]
            if asn in UNSURE:
                hand = "unsure"
                unsure += n
            else:
                hand = WRONG.get(asn, rule)
                if hand == rule:
                    right += n
                else:
                    wrong += n
            w.writerow([n, asn, org, rule, hand])
    sure = right + wrong
    print(f"sample {N} addresses, {len(counts)} organisations")
    print(f"agree {right}, disagree {wrong}, unsure {unsure}")
    print(f"error rate among those judged: {wrong / sure:.1%}")
    print(f"if every unsure were wrong: {(wrong + unsure) / N:.1%}")


if __name__ == "__main__":
    main()
