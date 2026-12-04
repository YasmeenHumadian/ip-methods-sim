"""Build the episode tables from the downloaded daily lists.

Run:   python realdata/build_tables.py

Reads data/raw/blocklist-abuseipdb/db (see data/fetch_data.py) and writes, in data/derived/:
  episodes_g0.npz, episodes_g1.npz, episodes_g2.npz   one table per gap tolerance
  data_check.json                                      the numbers checked in Step 1
Takes about 10 minutes.
"""

import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from realdata.episodes import build_episodes, save_episodes  # noqa: E402

DB = ROOT / "data" / "raw" / "blocklist-abuseipdb" / "db"
OUT = ROOT / "data" / "derived"


def summary(table, n_days):
    length = (table["end"].astype(np.int32) - table["start"].astype(np.int32) + 1)
    done = ~table["censored"]
    L = np.sort(length[done])
    n_ips = len(np.unique(table["ip"]))
    per_ip = np.bincount(np.unique(table["ip"], return_inverse=True)[1])
    q = {f"q{int(p * 100)}": int(L[int(p * (len(L) - 1))]) for p in (0.1, 0.25, 0.5, 0.75, 0.9, 0.99)}
    return {
        "episodes_total": int(len(length)),
        "episodes_completed": int(done.sum()),
        "episodes_still_open_or_censored": int((~done).sum()),
        "addresses": int(n_ips),
        "addresses_with_2plus_episodes": int((per_ip >= 2).sum()),
        "share_addresses_with_2plus_episodes": round(float((per_ip >= 2).mean()), 4),
        "length_quantiles_completed": q,
        "share_completed_1_day": round(float((L == 1).mean()), 4),
        "share_completed_7_days_or_less": round(float((L <= 7).mean()), 4),
        "share_completed_30_days_or_more": round(float((L >= 30).mean()), 4),
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    result, info = build_episodes(DB, gaps=(0, 1, 2),
                                  progress=lambda k, n: print(f"  day {k}/{n}  ({time.time() - t0:.0f}s)", flush=True))
    check = {"info": {k: v for k, v in info.items()}, "seconds": round(time.time() - t0)}
    for g, table in result.items():
        save_episodes(OUT / f"episodes_g{g}.npz", table, info)
        check[f"gap_{g}"] = summary(table, info["n_days"])
        size = (OUT / f"episodes_g{g}.npz").stat().st_size / 1e6
        check[f"gap_{g}"]["file_mb"] = round(size, 1)
        print(f"gap {g}: {check[f'gap_{g}']}", flush=True)
    (OUT / "data_check.json").write_text(json.dumps(check, indent=2))
    print("done", flush=True)


if __name__ == "__main__":
    main()
