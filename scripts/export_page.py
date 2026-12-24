"""Write what the page shows: docs/data.js, and docs/pairs.js with minutes between places.
Also writes docs/plan/, the same plan for spreadsheets and maps.

Only results are written: averages for each area, the new lines, and the map's pictures. The
source feeds and census files stay where Transport for Cairo publishes them.
"""

from __future__ import annotations

import base64
import csv
import json
from pathlib import Path

import numpy as np
import shapely
from make_map import SCALE, TALL, WIDE, pixels

from masar.geometry import Streets, shapes
from masar.names import district
from masar.network import KIND_NAMES, KM
from masar.work import Work

ROOT = Path(__file__).resolve().parent.parent
DATA, DOCS = ROOT / "data", ROOT / "docs"
WRONG = {  # what evaluate.py calls each test, in Arabic
    "Half as many riders": "نصف عدد الركاب",
    "Half as many again": "ركاب أكثر بمقدار النصف",
    "Much shorter trips": "رحلات أقصر بكثير",
    "Much longer trips": "رحلات أطول بكثير",
    "Trips to where people live, not to jobs": "رحلات إلى أماكن السكن لا إلى العمل",
    "Waiting feels no worse than riding": "الانتظار ليس أثقل من الركوب",
}


def encoded(way: np.ndarray) -> list[int]:
    """A street in tenths of a map pixel: the first point, then steps."""
    line = shapely.simplify(shapely.LineString(pixels(way)), 0.7)
    points = np.round(np.array(line.coords) * 10).astype(int)
    return np.r_[points[:1], np.diff(points, axis=0)].ravel().tolist()


def new_lines(work: Work, arabic: dict[str, str]) -> list[dict]:
    net, plan = work.net, work.plan
    streets = Streets(net, shapes(net, DATA))
    out = []
    for k, h in enumerate(plan.history):
        r = plan.recorded + k
        ways = np.flatnonzero(plan.net.line_route == r)
        a, b = plan.net.line_ptr[ways[0]], plan.net.line_ptr[ways[0] + 1]
        stops, way = plan.net.pos_stop[a:b], streets.along(plan.net.pos_stop[a:b])
        ends = [str(net.stop_name[s]) for s in stops[[0, -1]]]
        an_hour = float(plan.freq[ways[0]])
        out.append(
            {
                "en": ends,
                "ar": [arabic[e] for e in ends],
                "kind": h["kind"],
                "every": round(60 / an_hour, 1),
                "vehicles": round(float(plan.net.vehicles[r] * plan.level[r])),
                "km": round(float(np.hypot(*np.diff(way, axis=0).T).sum()), 1),
                "minutes": round(float(plan.net.run[a:b].sum())),
                "stops": len(stops),
                "saved": h["saved"],
                "total": h["total"],
                "way": encoded(way),
            }
        )
    return out


def places(work: Work) -> dict:
    net, c = work.net, work.census
    with np.load(DATA / "areas.npz") as f:
        kept = {k: f[k] for k in f.files}
    here = np.flatnonzero((kept["riders"] > 5) & np.isfinite(kept["before"]))
    names = sorted({str(c.district[i]) for i in here}, key=lambda d: district(d)[0])
    middle = np.array(
        [
            np.average(net.home_xy[m], axis=0, weights=net.people[m])
            for m in (net.home_area == i for i in here)
        ]
    )
    at = pixels(middle).round().astype(int)
    areas = [
        {
            "ar": str(c.name[i]),
            "en": str(c.name_en[i]),
            "in": names.index(str(c.district[i])),
            "at": at[k].tolist(),
            "people": round(float(kept["live"][i])),
            "trip": [round(float(kept[w][i]), 1) for w in ("before", "after")],
            "hour": [round(float(kept[w][i]), 3) for w in ("hour_now", "hour_plan")],
        }
        for k, i in enumerate(here)
    ]
    # job centres are named after the area they are in, and numbered when an area has several
    area = np.array([np.flatnonzero(c.name == n)[0] for n in net.job_name])
    spot = pixels(net.job_xy).round().astype(int)
    order = np.argsort(-net.jobs, kind="stable")
    seen: dict[str, int] = {}
    works = []
    for d in order:
        name, i = str(net.job_name[d]), area[d]
        seen[name] = seen.get(name, 0) + 1
        ar, en = district(c.district[i])
        works.append(
            {
                "ar": name,
                "en": str(c.name_en[i]),
                "in": [ar, en],
                "n": seen[name],
                "at": spot[d].tolist(),
                "jobs": round(float(net.jobs[d])),
            }
        )
    pairs = {
        k: base64.b64encode(kept[f"pairs_{k}"][np.ix_(order, here)].tobytes()).decode()
        for k in ("now", "plan")
    }
    return {
        "districts": [list(district(d)) for d in names],
        "areas": areas,
        "works": works,
        "pairs": pairs,
    }


def open_files(work: Work, lines: list[dict]) -> None:
    """The plan for other programs: service on every recorded route, and the new lines."""
    net, plan, folder = work.net, work.plan, DOCS / "plan"
    folder.mkdir(exist_ok=True)
    now, then = np.zeros(plan.recorded), np.zeros(plan.recorded)
    np.maximum.at(now, net.line_route, net.freq)
    np.maximum.at(then, net.line_route, plan.freq[: len(net.freq)])
    with (folder / "service.csv").open("w", encoding="utf-8", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(["route_id", "route", "vehicle", "an_hour_today", "an_hour_planned"])
        for r in np.argsort(net.route_id, kind="stable"):
            kind = KIND_NAMES[net.route_kind[r]]
            row = [net.route_id[r], net.route_name[r], kind, f"{now[r]:.2f}", f"{then[r]:.2f}"]
            out.writerow(row)
    streets, features = Streets(net, shapes(net, DATA)), []
    for k, line in enumerate(lines):
        a = plan.net.line_ptr[np.flatnonzero(plan.net.line_route == plan.recorded + k)[0]]
        stops = plan.net.pos_stop[a : a + line["stops"]]
        way = streets.along(stops) / KM
        about = {
            "line": f"M{k + 1}",
            "from": line["en"][0],
            "to": line["en"][1],
            "from_ar": line["ar"][0],
            "to_ar": line["ar"][1],
            "vehicle": line["kind"],
            "every_minutes": line["every"],
            "vehicles": line["vehicles"],
            "stops": [str(net.stop_name[s]) for s in stops],
        }
        path = {"type": "LineString", "coordinates": np.round(way, 5).tolist()}
        features.append({"type": "Feature", "properties": about, "geometry": path})
    text = json.dumps({"type": "FeatureCollection", "features": features}, ensure_ascii=False)
    (folder / "new-lines.geojson").write_text(text + "\n", encoding="utf-8")


def write(name: str, variable: str, value) -> None:
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    path = DOCS / name
    path.write_text(f"window.{variable} = {text};\n", encoding="utf-8")
    print(f"{name}: {path.stat().st_size / 1000:.0f} kB")


def main() -> None:
    work = Work(DATA)
    results = json.loads((DOCS / "results.json").read_text(encoding="utf-8"))
    arabic = json.loads((ROOT / "scripts" / "stops.ar.json").read_text(encoding="utf-8"))
    found = places(work)
    write("pairs.js", "MASAR_PAIRS", found.pop("pairs"))
    results.pop("new_lines")
    wrong = results.pop("if_the_model_is_wrong")
    lines = new_lines(work, arabic)
    open_files(work, lines)
    write(
        "data.js",
        "MASAR",
        {
            **results,
            "kinds": KIND_NAMES,
            "map": {"wide": WIDE, "tall": TALL, "km": round(SCALE, 3)},
            "labels": json.loads((DOCS / "map" / "places.json").read_text(encoding="utf-8")),
            "lines": lines,
            "wrong": [{"en": k, "ar": WRONG[k], **v} for k, v in wrong.items()],
            **found,
        },
    )


if __name__ == "__main__":
    main()
