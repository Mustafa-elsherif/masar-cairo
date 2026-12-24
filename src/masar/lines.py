"""Finding lines nobody runs: every pair of termini, priced by what riders would save.

This is column generation. The balance of passengers on today's network gives, for each stop
and each destination, how long people still have to go and how much service they see. That is
enough to price a line that does not exist: at each of its stops, some riders would find it
worth boarding, and each would save the difference. A line is worth running if that saving
beats what the same vehicles save where they are now, which is the price lam.

Candidates follow stretches that surveyed lines already drive, at the median speed recorded
there, so none needs a road that a microbus cannot use.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from numba import njit, prange
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

from .network import KIND_NAMES, STAND, Network

HUB_KM = 0.15  # stops this close are one place to a rider
SHORTEST, LONGEST = 15.0, 75.0  # minutes one way
TERMINI = 320
SERVICE = (4.0, 6.0, 10.0, 15.0, 20.0, 30.0)  # vehicles an hour that a new line may have


@dataclass
class Candidates:
    """Both directions of every candidate, one after the other: 2 i and 2 i + 1."""

    ptr: np.ndarray
    stop: np.ndarray
    run: np.ndarray
    minutes: np.ndarray  # there and back


def _hubs(net: Network):
    n = len(net.stop_xy)
    near = cKDTree(net.stop_xy).query_pairs(HUB_KM, output_type="ndarray")
    graph = csr_matrix((np.ones(len(near)), (near[:, 0], near[:, 1])), (n, n))
    count, hub = connected_components(graph, directed=False)
    busy = np.lexsort((np.diff(net.sp_ptr),))
    stand_in = np.empty(count, int)
    stand_in[hub[busy]] = busy  # the stop with most lines speaks for the hub
    return hub, stand_in


def _stretches(net: Network, hub: np.ndarray):
    """Median minutes between hubs that some road line serves one after the other."""
    metro = KIND_NAMES.index("metro")
    last = np.zeros(len(net.pos_stop), bool)
    last[net.line_ptr[1:] - 1] = True
    p = np.flatnonzero(~last & (net.route_kind[net.line_route[net.line_of]] != metro))
    a, b, t = hub[net.pos_stop[p]], hub[net.pos_stop[p + 1]], net.run[p]
    keep = a != b
    a, b, t = a[keep], b[keep], np.maximum(t[keep], 0.25)
    n = hub.max() + 1
    key = a * n + b
    order = np.lexsort((t, key))
    key, t = key[order], t[order]
    begin = np.flatnonzero(np.r_[True, key[1:] != key[:-1]])
    size = np.diff(np.r_[begin, len(key)])
    middle = t[begin + (size - 1) // 2]
    return csr_matrix((middle, (key[begin] // n, key[begin] % n)), (n, n))


def candidates(net: Network, riders: np.ndarray) -> Candidates:
    """The quickest way between every two of the busiest termini, there and back."""
    hub, stand_in = _hubs(net)
    graph = _stretches(net, hub)
    n = len(stand_in)
    ends = np.r_[net.line_ptr[:-1], net.line_ptr[1:] - 1]
    stops_here = np.bincount(hub[net.pos_stop[ends]], minlength=n).astype(float)
    through = np.bincount(hub, riders.sum(0), n)
    score = stops_here / stops_here.max() + through / through.max()
    termini = np.argsort(-score, kind="stable")[:TERMINI]
    far, before = dijkstra(graph, indices=termini, return_predecessors=True)
    ptr, stop, run, minutes = [0], [], [], []

    def add(i, end):
        path = [end]
        while path[-1] != termini[i]:
            path.append(before[i, path[-1]])
        path.reverse()
        stop.append(stand_in[path])
        run.append(np.r_[np.diff(far[i, path]), 0.0])
        ptr.append(ptr[-1] + len(path))

    for i in range(len(termini)):
        for j in range(i + 1, len(termini)):
            there, back = far[i, termini[j]], far[j, termini[i]]
            if min(there, back) >= SHORTEST and max(there, back) <= LONGEST:
                add(i, termini[j])
                add(j, termini[i])
                minutes.append(there + back)
    return Candidates(np.array(ptr), np.concatenate(stop), np.concatenate(run), np.array(minutes))


@njit(parallel=True, cache=True)
def _price(ptr, stop, run, lab, pull, riders, freqs, board):
    """For each direction and frequency: minutes saved an hour, and the fullest it would be."""
    n, D, F = len(ptr) - 1, lab.shape[0], len(freqs)
    saved, fullest = np.zeros((n, F)), np.zeros((n, F))
    for c in prange(n):
        a, b = ptr[c], ptr[c + 1]
        load = np.zeros((b - a, F))
        for d in range(D):
            v = lab[d, stop[b - 1]]
            off = b - 1  # where a rider for d would get off
            for k in range(b - 2, a - 1, -1):
                s = stop[k]
                ride = v + run[k]
                left = lab[d, s]
                if pull[d, s] > 0 and ride + board < left:
                    for i in range(F):
                        on = riders[d, s] * freqs[i] / (pull[d, s] + freqs[i])
                        saved[c, i] += on * (left - ride - board)
                        load[k - a, i] += on
                        load[off - a, i] -= on
                if left <= ride:
                    v, off = left, k
                else:
                    v = ride
        for i in range(F):
            now = 0.0
            for k in range(b - a):
                now += load[k, i]
                fullest[c, i] = max(fullest[c, i], now)
    return saved, fullest


@dataclass
class Offer:
    candidate: int
    kind: int
    freq: float
    vehicles: float
    gain: float  # weighted minutes saved an hour, after paying for the vehicles


def _alike(c: Candidates, i: int, j: int) -> float:
    a, b = (set(c.stop[c.ptr[2 * k] : c.ptr[2 * k + 1]].tolist()) for k in (i, j))
    return len(a & b) / min(len(a), len(b))


def offers(
    c: Candidates,
    labels,
    pull,
    riders,
    price: dict[int, float],
    seats: dict[int, float],
    board: float,
    banned: set[int],
    count: int,
) -> list[Offer]:
    """The most promising lines, best first, no two sharing more than half their stops."""
    freqs = np.array(SERVICE)
    saved, fullest = _price(c.ptr, c.stop, c.run, labels, pull, riders, freqs, board)
    vehicles = c.minutes[:, None] * freqs / 60 * STAND
    found = []
    for kind, lam in price.items():
        room = np.minimum(1, seats[kind] * freqs / np.maximum(fullest, 1e-9))
        gain = (saved * room).reshape(-1, 2, len(freqs)).sum(1) - lam * vehicles
        best = gain.argmax(1)
        top = gain[np.arange(len(gain)), best]
        for i in np.argsort(-top, kind="stable")[: 40 * count]:
            if int(i) not in banned:
                j = best[i]
                found.append(
                    Offer(int(i), kind, float(freqs[j]), float(vehicles[i, j]), float(top[i]))
                )
    found.sort(key=lambda o: -o.gain)
    chosen: list[Offer] = []
    for o in found:
        if all(_alike(c, o.candidate, x.candidate) <= 0.5 for x in chosen):
            chosen.append(o)
        if len(chosen) == count:
            break
    return chosen


def line(net: Network, stops, runs, kind: int, freq: float, seats: float) -> Network:
    """The network with one more route, given both its directions: stops, and the minutes from
    each to the next."""
    stops, runs = [np.asarray(s, int) for s in stops], [np.asarray(r, float) for r in runs]
    route, old = len(net.route_id), net.line_ptr[-1]
    name = f"{net.stop_name[stops[0][0]]} - {net.stop_name[stops[0][-1]]}"
    vehicles = sum(r.sum() for r in runs) * freq / 60 * STAND
    return replace(
        net,
        freq=np.r_[net.freq, freq, freq],
        line_route=np.r_[net.line_route, route, route],
        line_ptr=np.r_[net.line_ptr, old + len(stops[0]), old + len(stops[0]) + len(stops[1])],
        pos_stop=np.concatenate([net.pos_stop, *stops]),
        run=np.concatenate([net.run, *runs]),
        route_id=np.append(net.route_id, f"MASAR_{route}"),
        route_name=np.append(net.route_name, name),
        route_kind=np.r_[net.route_kind, kind],
        vehicles=np.r_[net.vehicles, vehicles],
        seats=np.r_[net.seats, seats],
    )


def with_line(net: Network, c: Candidates, offer: Offer, seats: float) -> Network:
    """The network with a candidate line, there and back."""
    i = 2 * offer.candidate
    ways = [slice(c.ptr[k], c.ptr[k + 1]) for k in (i, i + 1)]
    return line(
        net, [c.stop[w] for w in ways], [c.run[w] for w in ways], offer.kind, offer.freq, seats
    )
