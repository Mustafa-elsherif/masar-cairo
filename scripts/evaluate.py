"""Measure the plan: against today, against simpler plans, and with the demand model wrong.

Takes about an hour on two cores; name the parts to run only some: plans, gentler, wrong.
Writes docs/results.json, and data/areas.npz for the page.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from masar import demand, equity, network
from masar.assign import Taste
from masar.lines import Offer, _alike, candidates
from masar.plan import Planner
from masar.work import Settled, Work, settle

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
BEGIN = time.time()
NEVER = 999.0  # minutes, where nothing goes


def say(*words):
    print(f"{time.time() - BEGIN:6.0f} s", *words, flush=True)


def middle(v, w):
    order = np.argsort(v)
    total = np.cumsum(w[order])
    return float(v[order][np.searchsorted(total, total[-1] / 2)])


def summary(net, freq, riders, s: Settled) -> dict:
    """Averages for each rider."""
    n, used = riders.sum(), riders > 0
    fullest = np.maximum.reduceat(s.load, net.line_ptr[:-1])
    out = {
        "minutes": (s.waited + s.walked + s.rode) / n,
        "median": middle(s.minutes[used], riders[used]),
        "waiting": s.waited / n,
        "walking": s.walked / n,
        "riding": s.rode / n,
        "vehicles_boarded": s.boardings / n,
        "weighted": s.total / n,
        "fullest_line": float((fullest / (freq * net.seats[net.line_route])).max()),
        "still_moving": s.gap,
    }
    return {k: round(float(v), 4) for k, v in out.items()}


def measure(net, level, riders, taste=None, rounds=40):
    """Settle passengers and crowding under a plan: averages for each rider, and minutes for
    every pair of home and job centre."""
    freq = net.freq * level[net.line_route]
    s = settle(net, freq, riders, taste, rounds)
    s.minutes = np.where(np.isfinite(s.minutes), s.minutes, NEVER)
    return summary(net, freq, riders, s), s.minutes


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


def busiest_pairs(p: Planner, history) -> tuple:
    """A simpler plan: the same number of new lines, between the pairs of termini with the
    most trips from around one to around the other. p has moved service already, and moves it
    again around the new lines."""
    net, riders = p.net, p.riders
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
    chosen: list[int] = []
    for i in np.argsort(-flow, kind="stable"):  # no two over mostly the same streets
        if all(_alike(pool, i, j) <= 0.5 for j in chosen):
            chosen.append(i)
        if len(chosen) == len(history):
            break
    for i, h in zip(chosen, history, strict=True):
        kind = network.KIND_NAMES.index(h["kind"])
        vehicles = pool.minutes[i] * h["freq"] / 60 * network.STAND
        p._add(pool, Offer(int(i), kind, h["freq"], float(vehicles), 0.0))
    p.settle(50)
    return p.net, p.level


def by_pair(minutes, net, areas: int) -> np.ndarray:
    """Minutes from each area to each job centre, averaged over the people who can get there;
    255 where fewer than half can. Everything above 250 is written as 250."""
    out = np.full((len(net.jobs), areas), 255, np.uint8)
    for d, m in enumerate(minutes):
        ok = m < NEVER
        can = np.bincount(net.home_area[ok], net.people[ok], areas)
        total = np.bincount(net.home_area[ok], (m * net.people)[ok], areas)
        live = np.bincount(net.home_area, net.people, areas)
        here = (live > 0) & (can >= live / 2)
        out[d, here] = np.minimum(np.round(total[here] / can[here]), 250)
    return out


def areas(net, c, riders, now, then) -> tuple[dict, list, list]:
    """What the plan does for people living in each census area, for the city's share of jobs
    within an hour, and for each fifth of people by what their homes lack."""
    who, area, count = riders.sum(0), net.home_area, len(c.people)
    weight, live = np.bincount(area, who, count), np.bincount(area, net.people, count)

    def share(part, whole, empty):
        return np.divide(part, whole, out=np.full(count, empty), where=whole > 0)

    before, after = (
        share(np.bincount(area, (m * riders).sum(0), count), weight, np.nan) for m in (now, then)
    )
    reach = [((m <= 60) * net.jobs[:, None]).sum(0) / net.jobs.sum() for m in (now, then)]
    hour = [share(np.bincount(area, r * net.people, count), live, 0.0) for r in reach]
    city = [round(float((r * net.people).sum() / net.people.sum()), 4) for r in reach]
    score = equity.lacking(c)
    fifth = equity.fifths(score, c.people)
    first, saved = (now * riders).sum(0), ((now - then) * riders).sum(0)
    fifths = [
        {
            "minutes": round(float(first[m].sum() / who[m].sum()), 2),
            "saved": round(float(saved[m].sum() / who[m].sum()), 2),
            "riders_for_each_1000_people": round(
                float(1000 * who[m].sum() / net.people[m].sum()), 1
            ),
        }
        for m in (fifth[area] == k for k in range(5))
    ]
    kept = {
        "before": before,
        "after": after,
        "riders": weight,
        "live": live,
        "hour_now": hour[0],
        "hour_plan": hour[1],
        "fifth": fifth,
        "score": score,
        "pairs_now": by_pair(now, net, count),
        "pairs_plan": by_pair(then, net, count),
    }
    return kept, city, fifths


def plans(work: Work) -> dict:
    """Today against the plan, against moving service alone, and against a simpler plan."""
    net, plan, riders, c = work.net, work.plan, work.riders, work.census
    now, m_now = measure(net, np.ones(len(net.route_id)), riders)
    say("today", now)
    planner = Planner(net, riders)
    planner.settle(50)
    moved, m_moved = measure(net, planner.level, riders)
    say("service moved", moved)
    full, m_full = measure(plan.net, plan.level, riders)
    say("plan", full)
    simple, m_simple = measure(*busiest_pairs(planner, plan.history), riders)
    say("busiest pairs", simple)
    kept, city, fifths = areas(net, c, riders, m_now, m_full)
    np.savez_compressed(DATA / "areas.npz", **kept)
    return {
        "riders_an_hour": round(float(riders.sum())),
        "routes": len(net.route_id),
        "stops": len(net.stop_xy),
        "homes": len(net.people),
        "people": round(float(net.people.sum())),
        "vehicles": {
            k: round(float(net.vehicles[net.route_kind == i].sum()))
            for i, k in enumerate(network.KIND_NAMES)
        },
        "new_lines": plan.history,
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
        "jobs_within_an_hour": city,
        "fifths": fifths,
    }


def gentler(work: Work) -> dict:
    """The same new lines when no recorded route may lose more than a tenth, or a quarter."""
    net, riders, out = work.net, work.riders, {}
    _, m_now = measure(net, np.ones(len(net.route_id)), riders)
    for keep in (0.9, 0.75):
        p = Planner(net, riders, keep=keep)
        p.resume(work.plan)
        p.settle(60)
        r, m = measure(p.net, p.level, riders)
        out[f"No route keeps less than {keep:.0%}"] = {**r, **compare(m_now, m, riders)}
        say(keep, r)
    return {"gentler": out}


def wrong(work: Work) -> dict:
    """The plan under six sets of trips, or tastes, that it was not made for."""
    net, plan, out = work.net, work.plan, {}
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
    for name, k in worlds.items():
        q, taste = demand.morning(net, **k), k.get("taste")
        a, ma = measure(net, np.ones(len(net.route_id)), q, taste, 30)
        b, mb = measure(plan.net, plan.level, q, taste, 30)
        out[name] = {
            "riders_an_hour": round(float(q.sum())),
            "today": a["minutes"],
            "plan": b["minutes"],
            "waiting_today": a["waiting"],
            "waiting_plan": b["waiting"],
            **compare(ma, mb, q),
        }
        say(name, out[name])
    return {"if_the_model_is_wrong": out}


PARTS = {"plans": plans, "gentler": gentler, "wrong": wrong}


def main(parts: list[str]) -> None:
    work, path = Work(DATA, say), ROOT / "docs" / "results.json"
    found = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    for part in parts or PARTS:
        found.update(PARTS[part](work))
        path.write_text(json.dumps(found, indent=1, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
