"""One journey in words: where to wait, which vehicles to take, where to get off.

A strategy is not a timetable. At each stop there is a set of lines worth boarding, and the
rider takes whichever comes first, so a journey can go several ways. What is told here is the
likeliest way, with how likely each step is; the minutes are the average over all of them.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .assign import Taste, _labels, _reach
from .network import Network

MOST_LEGS = 12


@dataclass
class Leg:
    on_foot: bool
    minutes: float
    start: str
    end: str
    wait: float = 0.0  # average minutes for the first of all the lines worth boarding here
    lines: list[int] = field(default_factory=list)  # routes that take you this way, best first
    share: float = 1.0  # how often the first vehicle worth boarding goes this way
    stops: int = 0


@dataclass
class Journey:
    minutes: float
    legs: list[Leg]


def journey(net: Network, seen: np.ndarray, home: int, job: int, taste=None) -> Journey | None:
    """From a home to a job centre, given the vehicles an hour that have room at each place."""
    t = taste or Taste()
    S, P = len(net.stop_xy), len(net.pos_stop)
    lab, wlab, sumf, sumv, real, sumr = (np.empty(S) for _ in range(6))
    on, val, real_on, real_val = (np.empty(P) for _ in range(4))
    to = np.empty(S, np.int64)
    off, inset = np.empty(P, bool), np.empty(P, bool)
    room = 8 * (S + P) + 4 * len(net.wk_to)
    a, b = net.eg_ptr[job], net.eg_ptr[job + 1]
    _labels(
        net.eg_stop[a:b],
        net.eg_min[a:b],
        np.asarray(seen, float),
        net.pos_stop,
        net.run,
        net.first,
        net.sp_ptr,
        net.sp_pos,
        net.wk_ptr,
        net.wk_to,
        net.wk_min,
        t.wait,
        t.walk,
        t.board,
        lab,
        wlab,
        to,
        on,
        off,
        sumf,
        sumv,
        inset,
        val,
        np.empty(S + P, np.int64),
        np.empty(S + 2 * P, bool),
        np.empty(room),
        np.empty(room, np.int64),
        real,
        real_on,
        real_val,
        sumr,
    )
    n = len(net.people)
    cost, via, minutes = np.empty(n), np.empty(n, np.int64), np.empty(n)
    _reach(
        net.ac_ptr, net.ac_stop, net.ac_min, lab, real, t.walk, net.direct[job], cost, via, minutes
    )
    if not np.isfinite(minutes[home]):
        return None
    if via[home] < 0:
        return Journey(minutes[home], [Leg(True, minutes[home], "home", "work")])

    x = net.ac_stop[via[home]]
    legs = [Leg(True, net.ac_min[via[home]], "home", str(net.stop_name[x]))]
    route = net.line_route[net.line_of]
    while len(legs) < MOST_LEGS:
        here = str(net.stop_name[x])
        if wlab[x] <= lab[x]:
            y = to[x]
            if y < 0:
                walk = net.eg_min[a:b][net.eg_stop[a:b] == x].min()
                legs.append(Leg(True, walk, here, "work"))
                break
            links = slice(net.wk_ptr[x], net.wk_ptr[x + 1])
            walk = net.wk_min[links][net.wk_to[links] == y][0]
            legs.append(Leg(True, walk, here, str(net.stop_name[y])))
            x = y
            continue
        ways: dict[int, list] = {}  # where to get off: frequency, minutes, stops, lines
        for p in net.sp_pos[net.sp_ptr[x] : net.sp_ptr[x + 1]]:
            if inset[p]:
                q, ride = p + 1, net.run[p]
                while not off[q]:
                    ride += net.run[q]
                    q += 1
                w = ways.setdefault(int(net.pos_stop[q]), [0.0, 0.0, 0.0, []])
                w[0] += seen[p]
                w[1] += seen[p] * ride
                w[2] += seen[p] * (q - p)
                w[3].append((-seen[p], int(route[p])))
        y, (f, ride, stops, lines) = max(ways.items(), key=lambda kv: kv[1][0])
        order = list(dict.fromkeys(r for _, r in sorted(lines)))
        legs.append(
            Leg(
                False,
                ride / f,
                here,
                str(net.stop_name[y]),
                60 / sumf[x],
                order,
                f / sumf[x],
                round(stops / f),
            )
        )
        x = y
    return Journey(float(minutes[home]), legs)
