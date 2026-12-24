"""masar: plan the network, ask about a trip or an area, write the feed, or serve the page."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import ask, data, gtfs, serve
from .work import Work


def _trip(answer: dict) -> None:
    begin, end = answer["from"]["en"], answer["to"]["en"]
    print(f"{begin} to {end}, a weekday morning")

    def named(stop):
        return {"home": begin, "work": end}.get(stop, stop)

    for which, title in (("today", "Today"), ("plan", "With the plan")):
        told = answer[which]
        if told is None:
            print(f"\n{title}: no way there on the recorded routes")
            continue
        print(f"\n{title}: {told['minutes']:.0f} min")
        for leg in told["legs"]:
            if "walk" in leg:
                if leg["walk"] >= 0.5:
                    print(f"  walk {leg['walk']:.0f} min to {named(leg['to'])}")
                continue
            first = leg["lines"][0]
            others = len(leg["lines"]) - 1 + leg["others"]
            more = f", or {others} more" if others else ""
            often = "" if leg["share"] > 0.995 else f" ({leg['share']:.0%} of the time)"
            print(f"  wait {leg['wait']:.0f} min at {named(leg['at'])}")
            print(f"  ride {leg['ride']:.0f} min to {named(leg['to'])}{often}")
            print(f"       {first['kind']} {first['name']}{more}")


def _area(answer: dict) -> None:
    print(f"{answer['area']['en']}: {answer['people']:,} people")
    for which, title in (("today", "today"), ("plan", "with the plan")):
        a = answer[which]
        share = f"{a['jobs_within_an_hour']:.0%} of jobs within an hour"
        print(f"  {title}: {a['minutes']:.0f} min a trip, {share}")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="masar", description=__doc__)
    p.add_argument("--folder", type=Path, default=Path("data"), help="where files are kept")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("fetch", help="download the pinned source files and check them")
    q = sub.add_parser("plan", help="work out a new plan (about 40 minutes on two cores)")
    q.add_argument("--lines", type=int, default=30, help="how many new lines to try for")
    q = sub.add_parser("trip", help="the likeliest way from one area to another")
    q.add_argument("start")
    q.add_argument("end")
    q.add_argument("--json", action="store_true")
    q = sub.add_parser("area", help="what the plan does for people living in one area")
    q.add_argument("name")
    q.add_argument("--json", action="store_true")
    q = sub.add_parser("gtfs", help="write the plan as a GTFS feed")
    q.add_argument("path", type=Path)
    q.add_argument("--year", type=int, default=2027)
    q = sub.add_parser("serve", help="the page, with live answers about any trip")
    q.add_argument("--host", default="127.0.0.1")
    q.add_argument("--port", type=int, default=8000)
    q.add_argument("--page", type=Path, default=Path("docs"), help="the folder with the page")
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
    elif args.command == "serve":
        serve.run(work, args.page, args.host, args.port)
    else:
        try:
            if args.command == "trip":
                answer, show = ask.trip(work, args.start, args.end), _trip
            else:
                answer, show = ask.area(work, args.name), _area
        except ask.Unknown as problem:
            print(problem, file=sys.stderr)
            return 2
        print(json.dumps(answer, ensure_ascii=False)) if args.json else show(answer)
    return 0


if __name__ == "__main__":
    sys.exit(main())
