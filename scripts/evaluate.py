"""Measure the plan: against today, against simpler plans, and with the demand model wrong.

Needs data/plan.npz from scripts/make_plan.py. Takes about 45 minutes on two cores and
writes docs/results.json and data/areas.npz, which the page export reads.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from masar import demand, equity, network
from masar.assign import Taste
from masar.crowd import balance
from masar.lines import Offer, candidates
from masar.plan import Planner

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
BEGIN = time.time()


def say(*words):
    print(f"{time.time() - BEGIN:6.0f} s", *words, flush=True)


def middle(v, w):
    order = np.argsort(v)
    total = np.cumsum(w[order])
    return float(v[order][np.searchsorted(total, total[-1] / 2)])


def measure(net, level, riders, taste=None, rounds=40):
    """Settle passengers and crowding under a plan: averages for each rider, and minutes for
    every pair of home and job centre."""
    freq = net.freq * level[net.line_route]
    b = balance(net, freq, riders, taste, rounds, costs=True)
    r, n, used = b.result, riders.sum(), riders > 0
    load = np.maximum.reduceat(b.through + b.boarded, net.line_ptr[:-1])
    minutes = np.where(np.isfinite(r.minutes), r.minutes, 999)
    out = {
        "minutes": (r.waited + r.walked + r.rode) / n,
        "median": middle(minutes[used], riders[used]),
        "waiting": r.waited / n,
        "walking": r.walked / n,
        "riding": r.rode / n,
        "vehicles_boarded": r.boardings / n,
        "weighted": r.total / n,
        "fullest_line": float((load / (freq * net.seats[net.line_route])).max()),
        "still_moving": b.gap,
    }
    return {k: round(float(v), 4) for k, v in out.items()}, minutes


def compare(now, then, riders) -> dict:
    """What happens to riders, pair by pair."""
    d, w = (now - then)[riders > 0], riders[riders > 0]
    share = {
        k: round(float(w[m].sum() / w.sum()), 4)
        for k, m in {
            "gain_over_5": d > 5,
            "gain_over_1": d > 1,
            "lose_over_1": d < -1,
            "lose_over_5": d < -5,
        }.items()
    }
    return {**share, "saved": round(float((d * w).sum() / w.sum()), 3)}


def busiest_pairs(net, riders, plan) -> tuple:
    """A simpler plan: the same number of new lines, between the pairs of termini with the
    most trips from around one to around the other. Service is then moved as in the plan."""
    p = Planner(net, riders)
    p.settle(50)
    r = p.settle(4, count=8, stops=True)
    pool = candidates(net, r.riders)
    ends = np.array(
        [
            [pool.stop[pool.ptr[2 * i]], pool.stop[pool.ptr[2 * i + 1] - 1]]
            for i in range(len(pool.minutes))
        ]
    )
    home = cKDTree(net.stop_xy[np.unique(ends)])
    names = np.unique(ends)
    gap, near = home.query(net.home_xy)
    from_ = np.zeros((len(net.jobs), len(names)))
    for d in range(len(net.jobs)):
        from_[d] = np.bincount(near[gap < 1], riders[d][gap < 1], len(names))
    gap, near = home.query(net.job_xy)
    trips = np.zeros((len(names), len(names)))
    np.add.at(trips.T, near[gap < 1], from_[gap < 1])
    at = np.searchsorted(names, ends)
    flow = trips[at[:, 0], at[:, 1]] + trips[at[:, 1], at[:, 0]]
    chosen = np.argsort(-flow, kind="stable")[: len(plan.history)]
    for i, h in zip(chosen, plan.history, strict=True):
        kind = network.KIND_NAMES.index(h["kind"])
        vehicles = pool.minutes[i] * h["freq"] / 60 * network.STAND
        p._add(pool, Offer(int(i), kind, h["freq"], float(vehicles), 0.0))
    p.settle(50)
    return p.net, p.level


class Saved:
    def __init__(self):
        with np.load(DATA / "plan.npz") as f:
            self.level, self.moved = f["level"], f["moved"]
        self.net = network.Network.load(DATA / "plan_network.npz")
        self.history = json.loads((ROOT / "docs" / "lines.json").read_text(encoding="utf-8"))


def main() -> None:
    net, plan = network.Network.load(DATA / "network.npz"), Saved()
    riders = np.load(DATA / "riders.npy").astype(float)
    n, one = riders.sum(), np.ones(len(net.route_id))
    now, m_now = measure(net, one, riders)
    say("today", now)
    moved, m_moved = measure(net, plan.moved, riders)
    say("service moved", moved)
    full, m_full = measure(plan.net, plan.level, riders)
    say("plan", full)
    simple, m_simple = measure(*busiest_pairs(net, riders, plan), riders)
    say("busiest pairs", simple)
    out = {
        "riders_an_hour": round(float(n)),
        "routes": len(net.route_id),
        "stops": len(net.stop_xy),
        "homes": len(net.people),
        "people": round(float(net.people.sum())),
        "vehicles": {
            k: round(float(net.vehicles[net.route_kind == i].sum()))
            for i, k in enumerate(network.KIND_NAMES)
        },
        "new_lines": len(plan.history),
        "plans": {
            "Today": now,
            "Service moved": moved,
            "Service moved and new lines": full,
            "New lines between the busiest pairs": simple,
        },
        "riders": {
            "Service moved": compare(m_now, m_moved, riders),
            "Service moved and new lines": compare(m_now, m_full, riders),
            "New lines between the busiest pairs": compare(m_now, m_simple, riders),
        },
    }
    c = network.census(DATA)
    # areas: averages for riders living in each, and the jobs they can reach in an hour
    who = riders.sum(0)
    area, count = net.home_area, len(c.people)
    weight = np.bincount(area, who, count)

    def by_area(v):
        return np.divide(
            np.bincount(area, v, count), weight, out=np.full(count, np.nan), where=weight > 0
        )

    before, after = by_area((m_now * riders).sum(0)), by_area((m_full * riders).sum(0))
    total = net.jobs.sum()
    reach = [((m <= 60) * net.jobs[:, None]).sum(0) / total for m in (m_now, m_full)]
    live = np.bincount(area, net.people, count)
    hour = [
        np.divide(
            np.bincount(area, r * net.people, count), live, out=np.zeros(count), where=live > 0
        )
        for r in reach
    ]
    out["jobs_within_an_hour"] = [
        round(float((r * net.people).sum() / net.people.sum()), 4) for r in reach
    ]
    score = equity.lacking(c)
    fifth = equity.fifths(score, c.people)
    saved = ((m_now - m_full) * riders).sum(0)
    out["fifths"] = [
        {
            "minutes": round(float((m_now * riders).sum(0)[m].sum() / who[m].sum()), 2),
            "saved": round(float(saved[m].sum() / who[m].sum()), 2),
            "riders_for_each_1000_people": round(
                float(1000 * who[m].sum() / net.people[m].sum()), 1
            ),
        }
        for m in (fifth[area] == k for k in range(5))
    ]
    np.savez_compressed(
        DATA / "areas.npz",
        before=before,
        after=after,
        riders=weight,
        live=live,
        hour_now=hour[0],
        hour_plan=hour[1],
        fifth=fifth,
        score=score,
    )
    say("fifths", out["fifths"])

    near = cKDTree(net.job_xy).query(net.home_xy)[1]
    lived_in = np.bincount(near, net.people, len(net.jobs))
    worlds = {
        "Half as many riders": {"wanted": demand.WANTED / 2},
        "Half as many again": {"wanted": demand.WANTED * 1.5},
        "Much shorter trips": {"decay": demand.DECAY * 1.6},
        "Much longer trips": {"decay": demand.DECAY * 0.5},
        "Trips to where people live, not to jobs": {"jobs": lived_in},
        "Waiting feels no worse than riding": {"taste": Taste(wait=1.0)},
    }
    out["if_the_model_is_wrong"] = {}
    for name, k in worlds.items():
        q = demand.morning(net, **k)
        taste = k.get("taste")
        a, ma = measure(net, one, q, taste, 30)
        b, mb = measure(plan.net, plan.level, q, taste, 30)
        out["if_the_model_is_wrong"][name] = {
            "riders_an_hour": round(float(q.sum())),
            "today": a["minutes"],
            "plan": b["minutes"],
            "waiting_today": a["waiting"],
            "waiting_plan": b["waiting"],
            **compare(ma, mb, q),
        }
        say(name, out["if_the_model_is_wrong"][name])
    text = json.dumps(out, indent=1, allow_nan=False) + "\n"
    (ROOT / "docs" / "results.json").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
