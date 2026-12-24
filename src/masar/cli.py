"""masar: plan the network, ask about a trip or an area, and write the plan as a feed."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

from . import data, gtfs
from .journey import Journey, journey
from .names import district, search
from .network import KIND_NAMES, Census, Network
from .work import Work


def find(census: Census, text: str) -> int:
    hits = search(census, text)
    if not hits:
        raise SystemExit(f"No census area is called {text!r}. Try a district, such as Maadi.")
    return hits[0]


def label(census: Census, area: int) -> str:
    """An area's name with its district, in English where the census has it."""
    arabic, english = district(census.district[area])
    return f"{census.name_en[area] or census.name[area]}, {english or arabic}"


def middle(net: Network, area: int) -> np.ndarray:
    """Where the people of an area live, on average."""
    here = net.home_area == area
    if not here.any():
        raise SystemExit("Nobody is recorded as living there; try a neighbouring area.")
    return np.average(net.home_xy[here], axis=0, weights=net.people[here])


def _nearest(points: np.ndarray, at: np.ndarray) -> int:
    return int(np.hypot(*(points - at).T).argmin())


def typical(net: Network, area: int, minutes: np.ndarray) -> int:
    """The home in an area whose journey is the middle one: half its people have a shorter
    journey, and half a longer one or none."""
    here = np.flatnonzero(net.home_area == area)
    order = here[np.argsort(minutes[here], kind="stable")]
    held = np.cumsum(net.people[order])
    return int(order[np.searchsorted(held, held[-1] / 2)])


def tell(net: Network, j: Journey, begin: str, end: str) -> list[str]:
    out = []
    for leg in j.legs:
        start, stop = (
            begin if leg.start == "home" else leg.start,
            end if leg.end == "work" else leg.end,
        )
        if leg.on_foot:
            if leg.minutes >= 0.5:
                out.append(f"  walk {leg.minutes:.0f} min to {stop}")
            continue
        kinds = [KIND_NAMES[net.route_kind[r]] for r in leg.lines]
        what = f"{kinds[0]} {net.route_name[leg.lines[0]]}"
        if len(leg.lines) > 1:
            what += f", or {len(leg.lines) - 1} other lines"
        often = "" if leg.share > 0.995 else f" ({leg.share:.0%} of the time)"
        out.append(f"  wait {leg.wait:.0f} min at {start}")
        out.append(f"  ride {leg.minutes:.0f} min to {stop}{often}: {what}")
    return out


def _trip(work: Work, args) -> None:
    c, net = work.census, work.net
    a, b = find(c, args.start), find(c, args.end)
    middle(net, a)  # says so if nobody lives there
    job = _nearest(net.job_xy, middle(net, b))
    home = typical(net, a, work.settled("today").minutes[job])
    begin, end = label(c, a), label(c, b)
    print(f"{begin} to {end}, a weekday morning")
    for which, on in (("today", net), ("plan", work.plan.net)):
        j = journey(on, work.settled(which).seen, home, job)
        if j is None:
            print(f"\n{which}: no way by public transport or on foot")
            continue
        print(f"\n{'Today' if which == 'today' else 'With the plan'}: {j.minutes:.0f} min")
        print("\n".join(tell(on, j, begin, end)))


def _area(work: Work, args) -> None:
    c, net = work.census, work.net
    a = find(c, args.name)
    here = net.home_area == a
    q = work.riders[:, here]
    print(f"{label(c, a)} ({c.name[a]}): {c.people[a]:,.0f} people")
    for which, when in (("today", "today"), ("plan", "with the plan")):
        m = work.settled(which).minutes
        m = np.where(np.isfinite(m), m, 999)[:, here]
        trip = (m * q).sum() / max(q.sum(), 1e-9)
        near = ((m <= 60) * net.jobs[:, None]).sum(0) / net.jobs.sum()
        share = np.average(near, weights=net.people[here])
        print(f"  {when}: {trip:.0f} min a trip, {share:.0%} of jobs within an hour")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="masar", description=__doc__)
    p.add_argument("--folder", type=Path, default=Path("data"), help="where files are kept")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("fetch", help="download the pinned source files and check them")
    q = sub.add_parser("plan", help="work out a new plan (about an hour on two cores)")
    q.add_argument("--lines", type=int, default=30, help="how many new lines to try for")
    q = sub.add_parser("trip", help="the likeliest way from one area to another")
    q.add_argument("start")
    q.add_argument("end")
    q = sub.add_parser("area", help="what the plan does for people living in one area")
    q.add_argument("name")
    q = sub.add_parser("gtfs", help="write the plan as a GTFS feed")
    q.add_argument("path", type=Path)
    q.add_argument("--year", type=int, default=2027)
    args = p.parse_args(argv)
    work = Work(args.folder, lambda *w: print(*w, file=sys.stderr, flush=True))
    if args.command == "fetch":
        data.fetch(args.folder)
        print(f"{len(data.FILES)} files in {args.folder}, all as expected")
    elif args.command == "plan":
        work.make(args.lines)
        print(f"Plan written to {args.folder / 'plan.json'}")
    elif args.command == "gtfs":
        gtfs.write(work.plan, work.net, args.folder, args.path, args.year)
        print(f"Wrote {args.path}")
    else:
        {"trip": _trip, "area": _area}[args.command](work, args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
