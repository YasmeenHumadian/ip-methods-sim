"""Turn the daily abuse lists into abuse episodes.

An abuse episode is one unbroken run of days on which an address appears in the daily list.
A list is a list of worst offenders, so an episode is "an address kept showing up as abusive",
not "an address was blocked".

Gap tolerance g: an address missing from the list for g days or fewer is treated as still in the
same episode (the list can drop an address for a day for reasons that are not a real release).
All tolerances are built in one pass over the files.

Missing list days (the data has one): the previous day's list is carried forward, so a missing file
never looks like every address stopped at once.
"""

import datetime as dt
from pathlib import Path

import numpy as np

COLUMNS = ("ip", "start", "end", "idx", "gap_before", "censored")


def list_days(db_root):
    """Return (first_date, last_date, {date: path}) for every daily IPv4 list under db_root."""
    db_root = Path(db_root)
    files = {}
    for d in db_root.iterdir():
        if len(d.name) == 10 and d.name[:2] == "20" and d.is_dir():
            try:
                day = dt.date.fromisoformat(d.name)
            except ValueError:
                continue
            path = d / f"{d.name}.ipv4"
            if path.exists():
                files[day] = path
    if not files:
        raise ValueError(f"no daily lists found under {db_root}")
    return min(files), max(files), files


def read_list(path):
    """Addresses in one daily list, as a list of strings (comments and blank lines skipped)."""
    out = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if line and line[0] != "#":
                tok = line.split(None, 1)
                if tok:
                    out.append(tok[0])
    return out


def ip_to_int(text):
    a, b, c, d = text.split(".")
    return (int(a) << 24) | (int(b) << 16) | (int(c) << 8) | int(d)


class _State:
    """Bookkeeping for one gap tolerance."""

    def __init__(self, gap, capacity):
        self.gap = gap
        self.last = np.full(capacity, -1, dtype=np.int32)       # last day listed
        self.start = np.zeros(capacity, dtype=np.int32)         # first day of the open episode
        self.count = np.zeros(capacity, dtype=np.int32)         # episodes opened so far
        self.gap_before = np.full(capacity, -1, dtype=np.int32)  # unlisted days before the open episode
        self.closed = {name: [] for name in ("id", "start", "end", "idx", "gap_before")}

    def grow(self, capacity):
        pad = capacity - len(self.last)
        self.last = np.concatenate([self.last, np.full(pad, -1, dtype=np.int32)])
        self.start = np.concatenate([self.start, np.zeros(pad, dtype=np.int32)])
        self.count = np.concatenate([self.count, np.zeros(pad, dtype=np.int32)])
        self.gap_before = np.concatenate([self.gap_before, np.full(pad, -1, dtype=np.int32)])

    def step(self, day, ids):
        prev = self.last[ids]
        continuing = (prev >= 0) & (day - prev - 1 <= self.gap)
        starting = ~continuing
        ending = starting & (prev >= 0)
        if ending.any():
            e = ids[ending]
            self.closed["id"].append(e.copy())
            self.closed["start"].append(self.start[e].copy())
            self.closed["end"].append(self.last[e].copy())
            self.closed["idx"].append(self.count[e].copy())
            self.closed["gap_before"].append(self.gap_before[e].copy())
        s = ids[starting]
        if len(s):
            self.count[s] += 1
            self.gap_before[s] = np.where(prev[starting] >= 0, day - prev[starting] - 1, -1)
            self.start[s] = day
        self.last[ids] = day

    def finish(self, last_day):
        """Close every open episode. One counts as censored if it may still have been going."""
        seen = np.nonzero(self.last >= 0)[0].astype(np.int32)
        self.closed["id"].append(seen)
        self.closed["start"].append(self.start[seen].copy())
        self.closed["end"].append(self.last[seen].copy())
        self.closed["idx"].append(self.count[seen].copy())
        self.closed["gap_before"].append(self.gap_before[seen].copy())
        censored_open = (last_day - self.last[seen]) <= self.gap
        # episodes closed during the pass ended because the address stayed away longer than the tolerance
        n_closed_before = sum(len(a) for a in self.closed["id"][:-1])
        censored = np.concatenate([np.zeros(n_closed_before, dtype=bool), censored_open])
        return {name: np.concatenate(parts) for name, parts in self.closed.items()}, censored


def build_episodes(db_root, gaps=(0, 1, 2), first=None, last=None, progress=None):
    """Build episodes for each gap tolerance.

    Returns (result, info). result[g] is a dict of numpy arrays with the columns
    ip (uint32), start, end (day numbers counted from `first`), idx (1 for an address's first
    episode), gap_before (unlisted days before it, -1 for the first), censored, sorted by ip then start.
    info holds the first and last day, the days that were carried forward and the days counted.
    """
    first_day, last_day, files = list_days(db_root)
    first = first or first_day
    last = last or last_day
    n_days = (last - first).days + 1

    capacity = 3_000_000
    states = {g: _State(g, capacity) for g in gaps}
    index = {}          # address text -> id
    names = []          # id -> address text
    carried = []
    ids_prev = np.empty(0, dtype=np.int32)

    for k in range(n_days):
        day = first + dt.timedelta(days=k)
        path = files.get(day)
        if path is None:
            carried.append(day.isoformat())
            ids = ids_prev
        else:
            ips = read_list(path)
            ids_list = []
            for text in ips:
                i = index.get(text)
                if i is None:
                    i = len(names)
                    index[text] = i
                    names.append(text)
                ids_list.append(i)
            ids = np.unique(np.array(ids_list, dtype=np.int32))
            if len(names) > capacity:
                capacity *= 2
                for st in states.values():
                    st.grow(capacity)
        for st in states.values():
            st.step(k, ids)
        ids_prev = ids
        if progress and k % 200 == 0:
            progress(k, n_days)

    ip_ints = np.array([ip_to_int(t) for t in names], dtype=np.uint32)
    result = {}
    for g, st in states.items():
        cols, censored = st.finish(n_days - 1)
        order = np.lexsort((cols["start"], ip_ints[cols["id"]]))
        result[g] = {
            "ip": ip_ints[cols["id"]][order],
            "start": cols["start"][order].astype(np.uint16),
            "end": cols["end"][order].astype(np.uint16),
            "idx": cols["idx"][order].astype(np.uint16),
            "gap_before": cols["gap_before"][order].astype(np.int16),
            "censored": censored[order],
        }
    info = {"first": first.isoformat(), "last": last.isoformat(), "n_days": n_days,
            "carried_forward": carried, "n_addresses": len(names)}
    return result, info


def save_episodes(path, table, info):
    """Write one tolerance's table as a compressed file."""
    np.savez_compressed(path, **table, first=np.array(info["first"]), last=np.array(info["last"]))


def load_episodes(path):
    with np.load(path) as z:
        table = {name: z[name] for name in COLUMNS}
        info = {"first": str(z["first"]), "last": str(z["last"])}
    return table, info
