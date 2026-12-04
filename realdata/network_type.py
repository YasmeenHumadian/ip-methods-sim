"""Label each address as home ISP, mobile, cloud or other, from its organisation name.

The cumulative list in the data repo gives country, ASN and organisation for each address. Names are
matched against keyword lists, in this order: cloud and hosting, then mobile, then home ISP, and
everything else is "other". This is a rough label. realdata/check_network_type.py reports how often it is wrong
on a sample that was labelled by hand.

Run:   python realdata/network_type.py     (writes data/derived/network_type.npz, takes about 1 minute)
"""

import gzip
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from realdata.episodes import ip_to_int  # noqa: E402

TYPES = ("home_isp", "mobile", "cloud", "other")
HOME_ISP, MOBILE, CLOUD, OTHER = range(4)

CLOUD_WORDS = [
    r"amazon", r"\baws\b", r"google", r"microsoft", r"azure", r"digital ?ocean", r"alibaba", r"tencent",
    r"oracle", r"\bovh", r"hetzner", r"contabo", r"linode", r"vultr", r"choopa", r"akamai", r"cloudflare",
    r"leaseweb", r"scaleway", r"online s\.a\.s", r"hostinger", r"ionos", r"hostpapa", r"datacamp",
    r"ucloud", r"f\.n\.s\. holdings", r"rackspace", r"godaddy", r"namecheap", r"ibm", r"zenlayer",
    r"hosting", r"\bhost\b", r"\bhosts\b", r"cloud", r"\bservers?\b", r"data ?cent(er|re)s?", r"\bvps\b",
    r"colocation", r"\bcolo\b", r"dedicated", r"\bcdn\b", r"datacenter", r"quadranet", r"m247", r"psychz",
    r"cogent", r"heficed", r"packet", r"gcore", r"selectel", r"aruba", r"strato", r"fastly",
]
MOBILE_WORDS = [
    r"mobile", r"cellular", r"wireless", r"\blte\b", r"\bgsm\b", r"docomo", r"jio", r"airtel", r"safaricom",
    r"vodacom", r"movil", r"moviles", r"\bmtn\b", r"turkcell", r"telenor", r"t-mobile", r"vodafone", r"\b3g\b", r"\b4g\b", r"\b5g\b",
]
ISP_WORDS = [
    r"telecom", r"telekom", r"telecomunicaciones", r"telecomunicacoes", r"telefonica", r"broadband", r"\bcable\b",
    r"communications?", r"internet", r"\bisp\b", r"chinanet", r"unicom", r"comcast", r"charter", r"spectrum",
    r"verizon", r"at&t", r"backbone", r"fib(er|re)", r"\bdsl\b", r"adsl", r"ftth", r"rostelecom", r"viettel",
    r"vnpt", r"uninet", r"\btot\b", r"\bntt\b", r"kddi", r"softbank", r"network", r"\bnet\b", r"telco",
    r"telephone", r"cantv", r"orange", r"\bbt\b", r"sky ", r"liberty", r"telstra", r"\bkt\b", r"\bsk ", r"\blg ", r"wind tre",
]

_cloud = re.compile("|".join(CLOUD_WORDS), re.I)
_mobile = re.compile("|".join(MOBILE_WORDS), re.I)
_isp = re.compile("|".join(ISP_WORDS), re.I)


def classify(org):
    """Return the type code for one organisation name."""
    if not org or org.strip() in ("-", ""):
        return OTHER
    if _cloud.search(org):
        return CLOUD
    if _mobile.search(org):
        return MOBILE
    if _isp.search(org):
        return HOME_ISP
    return OTHER


LINE = re.compile(r"^(\S+)\s+#\s+(\S+)\s+(AS\d+|-|\S*)\s*(.*)$")


def read_cumulative(path):
    """Yield (ip text, country, asn, organisation) for each line of the cumulative list."""
    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as f:
        for line in f:
            m = LINE.match(line.rstrip("\n"))
            if m:
                yield m.group(1), m.group(2), m.group(3), m.group(4).strip()


def build(path):
    """Return (sorted ip ints, type codes, org counts) for every address in the cumulative list."""
    ips, types = [], []
    cache = {}
    counts = {}
    for ip, _cc, asn, org in read_cumulative(path):
        key = (asn, org)
        t = cache.get(key)
        if t is None:
            t = cache[key] = classify(org)
        ips.append(ip_to_int(ip))
        types.append(t)
        counts[key] = counts.get(key, 0) + 1
    ips = np.array(ips, dtype=np.uint32)
    types = np.array(types, dtype=np.uint8)
    order = np.argsort(ips, kind="stable")
    return ips[order], types[order], counts, cache


def lookup(ip_ints, table_ips, table_types):
    """Type code for each address in ip_ints; OTHER where the address is not in the table."""
    pos = np.searchsorted(table_ips, ip_ints)
    pos[pos >= len(table_ips)] = len(table_ips) - 1
    found = table_ips[pos] == ip_ints
    return np.where(found, table_types[pos], OTHER).astype(np.uint8)


def main():
    src = ROOT / "data" / "raw" / "blocklist-abuseipdb" / "abuseipdb-s100-all.ipv4.gz"
    ips, types, counts, _ = build(src)
    out = ROOT / "data" / "derived" / "network_type.npz"
    np.savez_compressed(out, ip=ips, type=types)
    share = np.bincount(types, minlength=4) / len(types)
    print("addresses", len(ips), "distinct (asn, org)", len(counts))
    for name, s in zip(TYPES, share):
        print(f"  {name}: {s:.3f}")
    print("written", out, round(out.stat().st_size / 1e6, 1), "MB")


if __name__ == "__main__":
    main()
