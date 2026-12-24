"""The planner: move vehicles to where they save people most, and add lines worth adding.

Vehicles stay within their kind, so a kind's count never changes. No recorded route loses
more than half its service, and none runs more often than the busiest one recorded today, a
vehicle a minute. Service follows a rule that generalises Mohring's square root:
each route's share of vehicles moves toward the point where one more vehicle would save as
much time on every route.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .assign import Taste, assign
from .crowd import Balance, balance, seen
from .lines import Offer, candidates, offers, with_line
from .network import KIND_NAMES, Network

KEEP, MOST = 0.5, 3.0  # a recorded route's service may halve or triple
TOP = 60.0  # vehicles an hour, the most that any route has today
TRIES, STEPS = 6, 6  # lines tried before each choice, and rounds of settling for each try
ENOUGH = 0.02  # stop when the best line saves less than this, in weighted minutes a rider
METRO = KIND_NAMES.index("metro")
NEW_KINDS = ("microbus", "minibus", "bus")


@dataclass
class Plan:
    net: Network  # recorded routes first, then the new ones
    level: np.ndarray  # each route's service as a multiple of net.freq
    recorded: int  # how many routes were there before
    history: list[dict] = field(default_factory=list)

    @property
    def freq(self) -> np.ndarray:
        return self.net.freq * self.level[self.net.line_route]


def _share(want, vehicles, low, high, total):
    """Scale what routes want until their vehicles add up, within each route's limits."""
    a, b = 1e-9, 1e9
    for _ in range(120):
        m = np.sqrt(a * b)
        x = np.clip(want * m, low, high)
        a, b = (m, b) if (x * vehicles).sum() < total else (a, m)
    return x


def _worth(net, slope_total) -> np.ndarray:
    """Weighted minutes saved an hour by one more vehicle on each route."""
    saved = -np.bincount(net.line_route, net.freq * slope_total, len(net.route_id))
    return saved / np.maximum(net.vehicles, 1e-9)


class Planner:
    """Passengers, crowding and service are moved together, a step at a time."""

    def __init__(
        self, net: Network, riders: np.ndarray, taste: Taste | None = None, keep: float = KEEP
    ):
        self.taste, self.riders, self.net, self.keep = taste or Taste(), riders, net, keep
        self.level = np.ones(len(net.route_id))
        self.recorded = len(net.route_id)
        kinds = range(len(KIND_NAMES))
        self.fleet = np.array([net.vehicles[net.route_kind == k].sum() for k in kinds])
        self.places = {k: net.seats[net.route_kind == k][0] for k in kinds if self.fleet[k] > 0}
        self.through = np.zeros(len(net.pos_stop))
        self.boarded = np.zeros(len(net.pos_stop))
        self.history: list[dict] = []
        self.price: dict[int, float] = {}

    def resume(self, plan: Plan) -> None:
        """Start from a plan and its new lines, brought within this planner's own limits."""
        self.net, self.level, self.recorded = plan.net, plan.level.copy(), plan.recorded
        self.through = np.zeros(len(self.net.pos_stop))
        self.boarded = np.zeros(len(self.net.pos_stop))
        low, high = self._limits()
        for kind in range(METRO):
            m = np.flatnonzero(self.net.route_kind == kind)
            if len(m):
                self.level[m] = _share(
                    self.level[m], self.net.vehicles[m], low[m], high[m], self.fleet[kind]
                )

    def _limits(self):
        """The least and most of each route's service, as multiples of what the network has."""
        new = np.arange(len(self.level)) >= self.recorded
        busiest = np.zeros(len(self.level))
        np.maximum.at(busiest, self.net.line_route, self.net.freq)
        room = np.maximum(TOP / np.maximum(busiest, 1e-9), 1)
        return np.where(new, 0.2, self.keep), np.where(new, room, np.minimum(MOST, room))

    def settle(self, steps: int, count: float = 0.0, move: bool = True, stops: bool = False):
        """steps rounds of: route everyone, average crowding, and (if move) shift vehicles."""
        net = self.net
        for k in range(steps):
            freq = net.freq * self.level[net.line_route]
            now, slope = seen(net, freq, self.through, self.boarded)
            last = k == steps - 1
            r = assign(net, now, self.riders, self.taste, stops=stops and last)
            step = 1 / (count + k + 1)
            self.through += step * (r.through - self.through)
            self.boarded += step * (r.boarded - self.boarded)
            grad = np.bincount(net.line_of, r.grad * slope, len(net.freq))
            worth = _worth(net, grad)
            low, high = self._limits()
            for kind in range(METRO):
                m = np.flatnonzero(net.route_kind == kind)
                inside = (self.level[m] > low[m] * 1.02) & (self.level[m] < high[m] * 0.98)
                if inside.any():
                    w = net.vehicles[m] * self.level[m]
                    self.price[kind] = float(np.average(worth[m][inside], weights=w[inside]))
                if move and not last:
                    want = self.level[m] * np.sqrt(np.maximum(worth[m], 1e-9))
                    x = _share(want, net.vehicles[m], low[m], high[m], self.fleet[kind])
                    mixed = np.sqrt(self.level[m] * x)
                    self.level[m] = _share(
                        mixed, net.vehicles[m], low[m], high[m], self.fleet[kind]
                    )
        self.last = r
        return r

    def _state(self):
        return (
            self.net,
            self.level.copy(),
            self.through.copy(),
            self.boarded.copy(),
            dict(self.price),
        )

    def _restore(self, state) -> None:
        self.net, level, through, boarded, price = state
        self.level, self.through, self.boarded = level.copy(), through.copy(), boarded.copy()
        self.price = dict(price)

    def _add(self, pool, offer: Offer) -> None:
        before = len(self.net.pos_stop)
        self.net = with_line(self.net, pool, offer, self.places[offer.kind])
        empty = np.zeros(len(self.net.pos_stop) - before)
        self.through = np.r_[self.through, empty]
        self.boarded = np.r_[self.boarded, empty]
        self.level = np.r_[self.level, 1.0]
        low, high = self._limits()
        m = np.flatnonzero(self.net.route_kind == offer.kind)
        self.level[m] = _share(
            self.level[m], self.net.vehicles[m], low[m], high[m], self.fleet[offer.kind]
        )

    def add_lines(self, most: int, report=None) -> None:
        """Add lines one at a time. The price of a line counts only the riders already at its
        stops, so the best few by price are each tried for real, against changing nothing."""
        n = self.riders.sum()
        r = self.settle(4, count=8, stops=True)
        pool = candidates(self.net, r.riders)
        banned: set[int] = set()
        while len(self.history) < most:
            price = {k: self.price[k] for k in map(KIND_NAMES.index, NEW_KINDS) if k in self.price}
            tries = offers(
                pool,
                r.labels,
                r.pull,
                r.riders,
                price,
                self.places,
                self.taste.board,
                banned,
                TRIES,
            )
            start = self._state()
            idle = self.settle(STEPS, count=4).total
            best, kept = None, None
            for offer in tries:
                self._restore(start)
                self._add(pool, offer)
                saved = idle - self.settle(STEPS, count=4, stops=True).total
                if best is None or saved > best[0]:
                    best, kept = (saved, offer), (self._state(), self.last)
            if best is None or best[0] / n < ENOUGH:
                self._restore(start)
                break
            state, r = kept
            self._restore(state)
            saved, offer = best
            banned.add(offer.candidate)
            self.history.append(
                {
                    "route": str(self.net.route_name[-1]),
                    "kind": KIND_NAMES[offer.kind],
                    "freq": offer.freq,
                    "vehicles": offer.vehicles,
                    "priced": offer.gain,
                    "saved": saved,
                    "total": r.total,
                }
            )
            if report:
                report(self.history[-1])

    def plan(self) -> Plan:
        return Plan(self.net, self.level.copy(), self.recorded, self.history)

    def check(self, rounds: int = 40, **kw) -> Balance:
        """The settled balance under the current plan, from nothing."""
        freq = self.net.freq * self.level[self.net.line_route]
        return balance(self.net, freq, self.riders, self.taste, rounds, **kw)
