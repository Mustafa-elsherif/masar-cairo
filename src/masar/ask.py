"""Answers about one trip or one area, as plain data for the command line and the server."""

from __future__ import annotations

import numpy as np

from .journey import Journey, journey
from .names import district, search
from .network import KIND_NAMES, Census, Network
from .work import Work

NEVER = 999.0
NAMED = 3  # lines named for each ride; the rest are counted


class Unknown(ValueError):
    """The question names a place that is not in the census, or where nobody lives."""


def find(census: Census, text: str) -> int:
    hits = search(census, text)
    if not hits:
        raise Unknown(f"No census area is called {text!r}. Try a district, such as Maadi.")
    return hits[0]


def label(census: Census, area: int) -> dict[str, str]:
    """An area's name with its district, in both languages where the census has them."""
    arabic, english = district(census.district[area])
    own, latin = str(census.name[area]), str(census.name_en[area])
    return {"ar": f"{own}، {arabic}", "en": f"{latin or own}, {english or arabic}"}


def middle(net: Network, area: int) -> np.ndarray:
    """Where the people of an area live, on average."""
    here = net.home_area == area
    if not here.any():
        raise Unknown("Nobody is recorded as living there; try a neighbouring area.")
    return np.average(net.home_xy[here], axis=0, weights=net.people[here])


def typical(net: Network, area: int, minutes: np.ndarray) -> int:
    """The home in an area whose journey is the middle one: half its people have a shorter
    journey, and half a longer one or none."""
    here = np.flatnonzero(net.home_area == area)
    order = here[np.argsort(minutes[here], kind="stable")]
    held = np.cumsum(net.people[order])
    return int(order[np.searchsorted(held, held[-1] / 2)])


def told(net: Network, j: Journey | None) -> dict | None:
    if j is None:
        return None
    legs = []
    for leg in j.legs:
        if leg.on_foot:
            legs.append({"walk": round(leg.minutes, 1), "to": leg.end})
            continue
        names = [
            {"kind": KIND_NAMES[net.route_kind[r]], "name": str(net.route_name[r])}
            for r in leg.lines[:NAMED]
        ]
        legs.append(
            {
                "wait": round(leg.wait, 1),
                "at": leg.start,
                "ride": round(leg.minutes, 1),
                "to": leg.end,
                "share": round(float(leg.share), 3),
                "lines": names,
                "others": max(0, len(leg.lines) - NAMED),
            }
        )
    return {"minutes": round(j.minutes, 1), "legs": legs}


def trip(work: Work, start: str, end: str) -> dict:
    """The likeliest way between two areas on a weekday morning, today and with the plan."""
    c, net = work.census, work.net
    a, b = find(c, start), find(c, end)
    middle(net, a)
    job = int(np.hypot(*(net.job_xy - middle(net, b)).T).argmin())
    now = work.settled("today")
    home = typical(net, a, now.minutes[job])
    plan = work.plan.net
    return {
        "from": label(c, a),
        "to": label(c, b),
        "today": told(net, journey(net, now.seen, home, job)),
        "plan": told(plan, journey(plan, work.settled("plan").seen, home, job)),
    }


def area(work: Work, name: str) -> dict:
    """What the plan does for the people of one area."""
    c, net = work.census, work.net
    a = find(c, name)
    middle(net, a)
    here = net.home_area == a
    q, out = work.riders[:, here], {}
    for which in ("today", "plan"):
        m = work.settled(which).minutes
        m = np.where(np.isfinite(m), m, NEVER)[:, here]
        near = ((m <= 60) * net.jobs[:, None]).sum(0) / net.jobs.sum()
        out[which] = {
            "minutes": round(float((m * q).sum() / max(q.sum(), 1e-9)), 1),
            "jobs_within_an_hour": round(float(np.average(near, weights=net.people[here])), 4),
        }
    return {"area": label(c, a), "people": round(float(c.people[a])), **out}
