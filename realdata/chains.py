"""Real listing histories ("chains") by network type, for the simulated attackers to replay.

A chain is every abuse episode of one real address, with days counted from that address's first listing.
The simulation gives each attacker one chain of its own network type, drawn uniformly over addresses (an address
with one short episode is as likely as one with a hundred), and starts it on a random day of the simulated year.
"""

import numpy as np

from realdata.network_type import TYPES


def build_chains(table, types):
    """Per type: (offsets, lengths, relative starts, relative ends) into flat arrays, one entry per address."""
    ip = table["ip"]
    s = table["start"].astype(np.int32)
    e = table["end"].astype(np.int32)
    new = np.ones(len(ip), dtype=bool)
    new[1:] = ip[1:] != ip[:-1]
    first_row = np.nonzero(new)[0]
    lengths = np.diff(np.append(first_row, len(ip)))
    first_start = np.repeat(s[first_row], lengths)
    rel_s = (s - first_start).astype(np.uint16)
    rel_e = (e - first_start).astype(np.uint16)
    addr_type = types[first_row]
    out = []
    for k in range(len(TYPES)):
        sel = np.nonzero(addr_type == k)[0]
        out.append((first_row[sel].astype(np.int64), lengths[sel].astype(np.int64), rel_s, rel_e))
    return out


def type_mix(network_type_types):
    """Share of each network type among the addresses in the real network-type file."""
    counts = np.bincount(network_type_types, minlength=len(TYPES))
    return counts / counts.sum()
