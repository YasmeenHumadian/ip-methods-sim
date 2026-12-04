"""Download the public data the real-data experiments need.

Run from anywhere:   python data/fetch_data.py

It copies one public repository into data/raw/ (never committed to git, about 1.5 GB):
  borestad/blocklist-abuseipdb   one list of the worst-offending IPs per day, 2 Nov 2022 onward,
                                 plus a cumulative list with country, ASN and organisation.

Nothing here is read as code. The files are plain text lists. If a copy is already there, the script
checks it and does not download again.
"""

import subprocess
import sys
from pathlib import Path

RAW = Path(__file__).resolve().parent / "raw"
REPO_URL = "https://github.com/borestad/blocklist-abuseipdb"
TARGET = RAW / "blocklist-abuseipdb"


def check_download(target=TARGET):
    """Return (number of daily lists, first day, last day). Raises if the folder looks wrong."""
    db = target / "db"
    days = sorted(p.name for p in db.iterdir() if p.is_dir() and len(p.name) == 10 and p.name[:2] == "20")
    if not days:
        raise RuntimeError(f"No daily lists found in {db}")
    if not (target / "abuseipdb-s100-all.ipv4.gz").exists():
        raise RuntimeError("The cumulative list abuseipdb-s100-all.ipv4.gz is missing")
    return len(days), days[0], days[-1]


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    if not TARGET.exists():
        print(f"Downloading {REPO_URL} (about 1.5 GB, this can take several minutes)...")
        subprocess.run(["git", "clone", "--depth", "1", REPO_URL, str(TARGET)], check=True)
    n, first, last = check_download()
    print(f"OK: {n} daily lists, {first} to {last}, in {TARGET}")


if __name__ == "__main__":
    try:
        main()
    except Exception as err:  # keep the message plain for people who are not used to tracebacks
        print(f"Could not finish: {err}", file=sys.stderr)
        sys.exit(1)
