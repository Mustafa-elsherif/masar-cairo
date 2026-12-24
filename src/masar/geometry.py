"""Where every line runs on the ground: the surveyed shape of each, cut at its stops.

The planner needs only minutes. The map needs streets, and a new line needs one too: it is
stitched from the pieces of surveyed lines that it follows.
"""

from __future__ import annotations

import csv
import io
import zipfile
from pathlib import Path

import numpy as np

from .lines import _hubs
from .network import KM, Network


def _read(path: Path) -> dict[str, list[np.ndarray]]:
    """The shapes of each route in one feed, in km."""
    with zipfile.ZipFile(path) as z:
        with z.open("trips.txt") as f:
            rows = csv.DictReader(io.TextIOWrapper(f, "utf-8-sig"))
            used = {(r["route_id"], r["shape_id"]) for r in rows}
        with z.open("shapes.txt") as f:
            rows = csv.reader(io.TextIOWrapper(f, "utf-8-sig"))
            head = next(rows)
            at = [head.index(f"shape_{k}") for k in ("id", "pt_sequence", "pt_lon", "pt_lat")]
            points: dict[str, list] = {}
            for r in rows:
                points.setdefault(r[at[0]], []).append(
                    (int(r[at[1]]), float(r[at[2]]), float(r[at[3]]))
                )
    out: dict[str, list[np.ndarray]] = {}
    for route, shape in sorted(used):
        if shape in points:
            out.setdefault(route, []).append(np.array(sorted(points[shape]))[:, 1:] * KM)
    return out


def shapes(net: Network, folder: Path) -> list[np.ndarray]:
    """The way each recorded line drives, picked by where it starts and ends."""
    known = {**_read(Path(folder) / "roads.zip"), **_read(Path(folder) / "metro.zip")}
    out = []
    for k in range(len(net.line_ptr) - 1):
        route = str(net.route_id[net.line_route[k]])
        a, b = net.pos_stop[net.line_ptr[k]], net.pos_stop[net.line_ptr[k + 1] - 1]
        ends = net.stop_xy[[a, b]]
        if route in known:
            out.append(min(known[route], key=lambda s: np.hypot(*(s[[0, -1]] - ends).T).sum()))
    return out


def cut(shape: np.ndarray, stops: np.ndarray) -> np.ndarray:
    """The point of the shape that belongs to each stop, in order and never going back: the
    choice with the smallest total of squared distances."""
    gap = ((stops[:, None] - shape[None]) ** 2).sum(2)
    came = np.zeros(gap.shape, int)
    total = gap[0]
    for i in range(1, len(stops)):
        low = np.minimum.accumulate(total)
        first = np.r_[True, total[1:] < low[:-1]]  # where each running minimum was set
        came[i] = np.maximum.accumulate(np.where(first, np.arange(len(shape)), 0))
        total = low + gap[i]
    at = np.empty(len(stops), int)
    at[-1] = total.argmin()
    for i in range(len(stops) - 1, 0, -1):
        at[i - 1] = came[i, at[i]]
    return at


class Streets:
    """Looks up the way between two places that some recorded line serves one after the other."""

    def __init__(self, net: Network, ways: list[np.ndarray]):
        self.net, self.ways = net, ways
        self.hub = _hubs(net)[0]
        self.pieces: dict[tuple[int, int], tuple[int, int]] = {}
        last = set((net.line_ptr[1:] - 1).tolist())
        for k in range(len(ways)):
            for p in range(net.line_ptr[k], net.line_ptr[k + 1]):
                if p not in last:
                    key = int(self.hub[net.pos_stop[p]]), int(self.hub[net.pos_stop[p + 1]])
                    if key not in self.pieces or net.run[p] < net.run[self.pieces[key][1]]:
                        self.pieces[key] = (k, p)
        self.cuts: dict[int, np.ndarray] = {}

    def between(self, a: int, b: int) -> np.ndarray:
        k, p = self.pieces[int(self.hub[a]), int(self.hub[b])]
        if k not in self.cuts:
            here = slice(self.net.line_ptr[k], self.net.line_ptr[k + 1])
            self.cuts[k] = cut(self.ways[k], self.net.stop_xy[self.net.pos_stop[here]])
        at = self.cuts[k]
        i = p - self.net.line_ptr[k]
        return self.ways[k][at[i] : at[i + 1] + 1]

    def along(self, stops: np.ndarray) -> np.ndarray:
        """The way through a list of stops, for a line that nobody recorded."""
        parts = [self.between(a, b) for a, b in zip(stops[:-1], stops[1:], strict=True)]
        way = np.concatenate(parts)
        return way[np.r_[True, (np.diff(way, axis=0) != 0).any(1)]]
