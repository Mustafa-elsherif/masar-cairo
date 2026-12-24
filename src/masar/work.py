"""One folder holding the city, the plan, and both once passengers have settled.

Reading the feeds takes seconds, but settling passengers takes minutes, so each result is
kept in the folder. Results are named after the plan they came from: change the plan and
they are worked out again.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

import numpy as np

from . import data, demand, network
from .crowd import balance
from .lines import line
from .network import KIND_NAMES, Census, Network
from .plan import Plan, Planner

SHIPPED = Path(__file__).with_name("plan.json")


@dataclass
class Settled:
    """Passengers and crowding at rest under one set of services."""

    minutes: np.ndarray  # real ones, job centre by home; inf where nothing goes
    seen: np.ndarray  # vehicles an hour with room, at each place in each line
    load: np.ndarray  # passengers an hour on board when leaving each place
    waited: float  # real minutes, all passengers
    walked: float
    rode: float
    boardings: float
    total: float  # weighted minutes, all passengers
    gap: float


def settle(net: Network, freq, riders, taste=None, rounds: int = 40) -> Settled:
    b = balance(net, freq, riders, taste, rounds, costs=True)
    r = b.result
    return Settled(
        r.minutes,
        b.seen,
        b.through + b.boarded,
        r.waited,
        r.walked,
        r.rode,
        r.boardings,
        r.total,
        b.gap,
    )


def dump(plan: Plan) -> dict:
    """A plan as plain numbers. Stops are positions in the network built from the pinned data."""
    net, old = plan.net, plan.recorded
    new = []
    for k, h in enumerate(plan.history):
        ways = np.flatnonzero(net.line_route == old + k)
        parts = [slice(net.line_ptr[w], net.line_ptr[w + 1]) for w in ways]
        new.append(
            {
                **h,
                "level": round(float(plan.level[old + k]), 4),
                "stops": [net.pos_stop[p].tolist() for p in parts],
                "run": [[round(float(m), 3) for m in net.run[p]] for p in parts],
            }
        )
    service = zip(net.route_id[:old], plan.level[:old], strict=True)
    return {"service": {str(r): round(float(v), 4) for r, v in service}, "new": new}


def load(net: Network, saved: dict) -> Plan:
    """The plan put back on today's network."""
    level = [saved["service"][str(r)] for r in net.route_id]
    recorded = len(level)
    for n in saved["new"]:
        kind = KIND_NAMES.index(n["kind"])
        seats = net.seats[net.route_kind == kind][0]
        net = line(net, n["stops"], n["run"], kind, n["freq"], seats)
        level.append(n["level"])
    history = [{k: v for k, v in n.items() if k not in ("stops", "run")} for n in saved["new"]]
    return Plan(net, np.array(level), recorded, history)


class Work:
    def __init__(self, folder: str | Path = "data", say: Callable[..., None] = print):
        self.folder, self.say = Path(folder), say

    def _kept(self, name: str, make: Callable[[], dict]) -> dict:
        path = self.folder / name
        if not path.exists():
            np.savez_compressed(path, **make())
        with np.load(path, allow_pickle=False) as f:
            return {k: f[k] for k in f.files}

    @cached_property
    def net(self) -> Network:
        path = self.folder / "network.npz"
        if not path.exists():
            self.say("Reading the feeds and the census")
            network.build(data.fetch(self.folder)).save(path)
        return Network.load(path)

    @cached_property
    def census(self) -> Census:
        return network.census(data.fetch(self.folder, ["census.geojson"]))

    @cached_property
    def riders(self) -> np.ndarray:
        def make():
            self.say("Working out who rides today: about 2 minutes")
            return {"riders": demand.morning(self.net).astype("f4")}

        return self._kept("riders.npz", make)["riders"].astype(float)

    @cached_property
    def saved(self) -> dict:
        own = self.folder / "plan.json"
        return json.loads((own if own.exists() else SHIPPED).read_text(encoding="utf-8"))

    @cached_property
    def plan(self) -> Plan:
        return load(self.net, self.saved)

    def make(self, lines: int) -> Plan:
        """Work out a plan from nothing: move service, then add lines one at a time."""
        riders = self.riders
        n = riders.sum()
        self.say(f"{n:,.0f} riders an hour")
        planner = Planner(self.net, riders)
        planner.settle(50)
        self.say(f"service moved: {planner.last.total / n:.2f} weighted minutes a rider")

        def report(h):
            what = f"{h['route']} ({h['kind']}, {h['freq']:.0f} an hour)"
            self.say(f"{what}: {h['total'] / n:.2f}")

        planner.add_lines(lines, report=report)
        planner.settle(25, count=6)
        for h in planner.history:
            h.update({k: round(h[k] / n, 4) for k in ("total", "priced", "saved")})
        text = json.dumps(dump(planner.plan()), ensure_ascii=False, separators=(",", ":"))
        (self.folder / "plan.json").write_text(text + "\n", encoding="utf-8")
        self.__dict__.pop("saved", None)
        self.__dict__.pop("plan", None)
        return self.plan

    def settled(self, which: str) -> Settled:
        """which is "today" or "plan"."""
        mark = "today"
        if which == "plan":
            text = json.dumps(self.saved, sort_keys=True).encode()
            mark = "plan_" + hashlib.sha256(text).hexdigest()[:12]

        def make():
            self.say(f"Settling passengers under {which}'s services: about 2 minutes")
            net, freq = self.net, self.net.freq
            if which == "plan":
                net, freq = self.plan.net, self.plan.freq
            s = settle(net, freq, self.riders)
            return {k: np.asarray(v, "f4") for k, v in vars(s).items()}

        kept = self._kept(f"settled_{mark}.npz", make)
        return Settled(**{k: v if v.ndim else float(v) for k, v in kept.items()})
