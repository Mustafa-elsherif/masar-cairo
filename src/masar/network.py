"""The morning-peak network as arrays: lines, stops, walking links, homes and job centres.

A line is one route in one direction. A route's two directions share its vehicles, so what
the planner may change is each route's service, up or down, within its own kind of vehicle:
an eight-seat Suzuki cannot take over a bus line, and the metro is left as it is.
"""

from __future__ import annotations

import csv
import io
import json
import zipfile
from dataclasses import dataclass, fields
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

FROM, TO = 7.0, 9.0  # the morning hours whose departures count
WALK_KMH, DETOUR = 4.5, 1.3  # walking speed, and streets against straight lines
TO_STOP_KM, CHANGE_KM, ON_FOOT_KM = 1.2, 0.5, 2.5  # straight-line reach of each kind of walk
STAND = 1.15  # layover: a vehicle's round trip takes this much longer than its two runs
LAT0 = 30.05
KM = np.array([111.32 * np.cos(np.radians(LAT0)), 110.86])
KINDS = {  # agency in the feed: (kind of vehicle, places in it)
    "P_O_14": ("microbus", 14),
    "P_B_8": ("suzuki", 8),
    "COOP": ("cooperative", 29),
    "BOX": ("box", 12),
    "CTA": ("bus", 80),
    "CTA_M": ("minibus", 33),
    "AGY": ("private bus", 49),
    "GRN": ("private bus", 49),
    "MSR": ("private bus", 49),
    "NAT": ("metro", 1800),
}
KIND_NAMES = ["microbus", "suzuki", "cooperative", "box", "bus", "minibus", "private bus", "metro"]


@dataclass
class Network:
    # lines
    freq: np.ndarray  # vehicles an hour, now
    line_route: np.ndarray
    line_ptr: np.ndarray  # places of line k are line_ptr[k] : line_ptr[k + 1]
    pos_stop: np.ndarray
    run: np.ndarray  # minutes from a place to the next, stop included; 0 at the end of a line
    # routes
    route_id: np.ndarray
    route_name: np.ndarray
    route_kind: np.ndarray  # position in KIND_NAMES
    vehicles: np.ndarray  # needed now
    seats: np.ndarray
    # stops
    stop_xy: np.ndarray  # km east and north of 0 E, 0 N, flat at Cairo's latitude
    stop_name: np.ndarray
    wk_ptr: np.ndarray
    wk_to: np.ndarray
    wk_min: np.ndarray
    # homes: 9,564 hexagons with people in them
    home_xy: np.ndarray
    people: np.ndarray
    home_area: np.ndarray  # the census area each is in
    ac_ptr: np.ndarray
    ac_stop: np.ndarray
    ac_min: np.ndarray
    # job centres
    job_xy: np.ndarray
    jobs: np.ndarray
    job_name: np.ndarray
    eg_ptr: np.ndarray
    eg_stop: np.ndarray
    eg_min: np.ndarray
    direct: np.ndarray  # minutes on foot, job centre by home; inf beyond reach

    def __post_init__(self):
        P = len(self.pos_stop)
        self.line_of = np.repeat(np.arange(len(self.freq)), np.diff(self.line_ptr))
        self.first = np.zeros(P, bool)
        self.first[self.line_ptr[:-1]] = True
        self.sp_pos = np.argsort(self.pos_stop, kind="stable")
        counts = np.bincount(self.pos_stop, minlength=len(self.stop_xy))
        self.sp_ptr = np.concatenate([[0], np.cumsum(counts)])

    def save(self, path: Path) -> None:
        np.savez_compressed(path, **{f.name: getattr(self, f.name) for f in fields(self)})

    @classmethod
    def load(cls, path: Path) -> Network:
        with np.load(path, allow_pickle=False) as f:
            return cls(**{k.name: f[k.name] for k in fields(cls)})


def _table(z: zipfile.ZipFile, name: str) -> dict[str, list[str]]:
    with z.open(name) as f:
        rows = csv.reader(io.TextIOWrapper(f, "utf-8-sig"))
        head = next(rows)
        cols = list(zip(*rows, strict=True))
    return dict(zip([h.strip() for h in head], cols, strict=True))


def _minutes(times) -> np.ndarray:
    a = np.array([t.split(":") for t in times], float)
    return a @ [60, 1, 1 / 60]


def _lines(path: Path, service: set[str], start: float, stop: float) -> tuple[list, dict]:
    """Every route-direction leaving between two hours: its stops, run times and departures."""
    with zipfile.ZipFile(path) as z:
        trips, times = _table(z, "trips.txt"), _table(z, "stop_times.txt")
        routes, stops = _table(z, "routes.txt"), _table(z, "stops.txt")
    kept = [i for i, s in enumerate(trips["service_id"]) if s in service]
    line_of_trip = {
        trips["trip_id"][i]: (trips["route_id"][i], trips["direction_id"][i]) for i in kept
    }
    trip = np.array(times["trip_id"])
    seq = np.array(times["stop_sequence"], int)
    at, out = _minutes(times["arrival_time"]), _minutes(times["departure_time"])
    where = np.array(times["stop_id"])
    order = np.lexsort((seq, trip))
    trip, at, out, where = trip[order], at[order], out[order], where[order]
    begin = np.flatnonzero(np.r_[True, trip[1:] != trip[:-1]])
    end = np.r_[begin[1:], len(trip)]
    found: dict = {}
    for a, b in zip(begin, end, strict=True):
        key = line_of_trip.get(trip[a])
        if key and start * 60 <= out[a] < stop * 60 and b - a > 1:
            found.setdefault(key, {}).setdefault(tuple(where[a:b]), []).append(at[a:b] - at[a])
    lines = []
    for (route, _), patterns in sorted(found.items()):
        pattern, clock = max(patterns.items(), key=lambda kv: (len(kv[1]), kv[0]))
        n = sum(len(v) for v in patterns.values())
        lines.append((route, pattern, np.diff(np.median(clock, axis=0)), n / (stop - start)))
    names = {
        r: (n, a)
        for r, n, a in zip(
            routes["route_id"], routes["route_long_name"], routes["agency_id"], strict=True
        )
    }
    xy = np.column_stack([np.array(stops["stop_lon"], float), np.array(stops["stop_lat"], float)])
    place = dict(zip(stops["stop_id"], zip(stops["stop_name"], xy * KM, strict=True), strict=True))
    return [(line, names[line[0]]) for line in lines], place


def _links(a: np.ndarray, b: np.ndarray, reach: float):
    """For each point of a, the points of b within reach: pointers, targets, minutes on foot."""
    near = cKDTree(b).query_ball_point(a, reach, return_sorted=True)
    ptr = np.concatenate([[0], np.cumsum([len(n) for n in near])])
    to = np.concatenate([np.array(n, int) for n in near])
    from_ = np.repeat(np.arange(len(a)), np.diff(ptr))
    return ptr, to, np.hypot(*(a[from_] - b[to]).T) * DETOUR / WALK_KMH * 60


def _shape(feature) -> tuple[np.ndarray, list]:
    g = feature["geometry"]
    polygons = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
    rings = [np.array(p[0], float)[:, :2] * KM for p in polygons]
    return rings


def _centre(rings) -> np.ndarray:
    total, at = 0.0, np.zeros(2)
    for r in rings:
        x, y = (r - r[0]).T
        cross = x[:-1] * y[1:] - x[1:] * y[:-1]
        area = cross.sum() / 2
        if area:
            c = np.array([((x[:-1] + x[1:]) * cross).sum(), ((y[:-1] + y[1:]) * cross).sum()])
            at += abs(area) * (r[0] + c / (6 * area))
            total += abs(area)
    return at / total if total else rings[0].mean(0)


def _features(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))["features"]


def _clean(text) -> str:
    return " ".join(str(text or "").split())


def _inside(xy: np.ndarray, ring: np.ndarray) -> np.ndarray:
    x, y = xy.T
    odd = np.zeros(len(xy), bool)
    (x0, y0), (x1, y1) = ring[:-1].T, ring[1:].T
    for a, b, c, d in zip(x0, y0, x1, y1, strict=True):
        if b != d:
            odd ^= ((b > y) != (d > y)) & (x < a + (y - b) * (c - a) / (d - b))
    return odd


@dataclass
class Census:
    """The 2017 census for each shiyakha: who lives there and what their homes lack."""

    name: np.ndarray  # Arabic
    name_en: np.ndarray
    district: np.ndarray
    governorate: np.ndarray
    people: np.ndarray
    no_sewer: np.ndarray  # share of people not on the public sewer
    no_gas: np.ndarray  # share of buildings with no natural gas
    no_tap: np.ndarray  # share of people with no tap at home
    rings: list


def census(folder: Path) -> Census:
    rows = _features(folder / "census.geojson")
    p = [r["properties"] for r in rows]

    def col(name):
        return np.array([float(q.get(name) or 0) for q in p])

    def share(part, whole):
        return np.divide(part, whole, out=np.zeros(len(p)), where=whole > 0)

    sewer = [col(f"x2_{k}_ind") for k in ("pubnet", "locnet", "trench", "landfill", "other")]
    water = [
        col(f"x3_{k}_ind")
        for k in ("taphome", "tapbuild", "tapoutbuild", "pump", "wells", "bottled", "rainw")
    ]
    gas = col("x4_congas_y"), col("x4_congas_n")
    return Census(
        np.array([_clean(q["ssec_name_"]) for q in p]),
        np.array([_clean(q["name"]) for q in p]),
        np.array([_clean(q["sec_name"]) for q in p]),
        np.array([_clean(q["gov_name_e"]) for q in p]),
        col("x8_pop_total"),
        1 - share(sewer[0], sum(sewer)),
        share(gas[1], sum(gas)),
        1 - share(water[0], sum(water)),
        [_shape(r) for r in rows],
    )


def _job_centres(xy: np.ndarray, jobs: np.ndarray, size: float, keep: float):
    """Jobs gathered on a square grid; each centre sits at its jobs' middle."""
    cell = np.floor(xy / size).astype(int)
    _, at = np.unique(cell, axis=0, return_inverse=True)
    at = at.ravel()
    total = np.bincount(at, jobs)
    middle = np.column_stack([np.bincount(at, jobs * xy[:, i]) for i in (0, 1)])
    order = np.argsort(-total, kind="stable")
    enough = order[: np.searchsorted(np.cumsum(total[order]), keep * total.sum()) + 1]
    return middle[enough] / total[enough, None], total[enough]


def build(folder: Path, start: float = FROM, stop: float = TO) -> Network:
    folder = Path(folder)
    roads, place = _lines(folder / "roads.zip", {"Ground_Daily", "Ground_Weekdays"}, start, stop)
    metro, stations = _lines(folder / "metro.zip", {"winter_std"}, start, stop)
    place = {**place, **{("metro", k): v for k, v in stations.items()}}
    lines = roads + [((r, [("metro", s) for s in p], run, f), n) for (r, p, run, f), n in metro]
    used = sorted({s for (_, p, _, _), _ in lines for s in p}, key=str)
    stop_at = {s: i for i, s in enumerate(used)}
    stop_xy = np.array([place[s][1] for s in used])
    routes = sorted({line[0] for line, _ in lines})
    route_at = {r: i for i, r in enumerate(routes)}
    about = {line[0]: n for line, n in lines}
    kind = np.array([KIND_NAMES.index(KINDS[about[r][1]][0]) for r in routes])
    minutes, ways = np.zeros(len(routes)), np.zeros(len(routes))
    for (route, _, run, f), _ in lines:
        minutes[route_at[route]] += f * run.sum()
        ways[route_at[route]] += 1
    # A route surveyed in one direction only still has to drive back.
    vehicles = minutes / 60 * STAND * np.where(ways == 1, 2, 1)

    homes = _features(folder / "homes.geojson")
    home_xy = np.array([_centre(_shape(h)) for h in homes])
    people = np.array([float(h["properties"]["pop_2018_c"] or 0) for h in homes])
    jobs = np.array([float(h["properties"]["jobs_total"] or 0) for h in homes])
    job_xy, job_n = _job_centres(home_xy[jobs > 0], jobs[jobs > 0], 1.6, 0.97)
    home_xy, people = home_xy[people > 0], people[people > 0]
    c = census(folder)
    area = np.full(len(home_xy), -1)
    centre = np.array([_centre(r) for r in c.rings])
    for i, rings in enumerate(c.rings):
        for ring in rings:
            box = ((home_xy >= ring.min(0)) & (home_xy <= ring.max(0))).all(1) & (area < 0)
            j = np.flatnonzero(box)
            area[j[_inside(home_xy[j], ring)]] = i
    near = cKDTree(centre)
    lost = area < 0  # on a border or just outside: take the nearest area
    area[lost] = near.query(home_xy[lost])[1]
    job_area = np.full(len(job_xy), -1)
    for i, rings in enumerate(c.rings):
        for ring in rings:
            j = np.flatnonzero(job_area < 0)
            job_area[j[_inside(job_xy[j], ring)]] = i
    job_area[job_area < 0] = near.query(job_xy[job_area < 0])[1]

    wk = _links(stop_xy, stop_xy, CHANGE_KM)
    own = np.repeat(np.arange(len(stop_xy)), np.diff(wk[0])) == wk[1]
    ptr = np.concatenate([[0], np.cumsum(np.diff(wk[0]) - 1)])
    ac, eg = _links(home_xy, stop_xy, TO_STOP_KM), _links(job_xy, stop_xy, TO_STOP_KM)
    gap = np.hypot(*(job_xy[:, None] - home_xy[None]).transpose(2, 0, 1))
    direct = np.where(gap <= ON_FOOT_KM, gap * DETOUR / WALK_KMH * 60, np.inf)
    return Network(
        freq=np.array([line[3] for line, _ in lines]),
        line_route=np.array([route_at[line[0]] for line, _ in lines]),
        line_ptr=np.concatenate([[0], np.cumsum([len(line[1]) for line, _ in lines])]),
        pos_stop=np.array([stop_at[s] for line, _ in lines for s in line[1]]),
        run=np.concatenate([np.r_[line[2], 0.0] for line, _ in lines]),
        route_id=np.array(routes),
        route_name=np.array([_clean(about[r][0]) for r in routes]),
        route_kind=kind,
        vehicles=vehicles,
        seats=np.array([KINDS[about[r][1]][1] for r in routes], float),
        stop_xy=stop_xy,
        stop_name=np.array([_clean(place[s][0]) for s in used]),
        wk_ptr=ptr,
        wk_to=wk[1][~own],
        wk_min=wk[2][~own],
        home_xy=home_xy,
        people=people,
        home_area=area,
        ac_ptr=ac[0],
        ac_stop=ac[1],
        ac_min=ac[2],
        job_xy=job_xy,
        jobs=job_n,
        job_name=c.name[job_area],
        eg_ptr=eg[0],
        eg_stop=eg[1],
        eg_min=eg[2],
        direct=direct,
    )
