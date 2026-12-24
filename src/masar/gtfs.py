"""The plan as a GTFS feed, so that any trip planner can open it.

Service is written as headways over the morning peak (frequencies.txt with exact_times 0),
because that is what was planned: how often, not at which minute.
"""

from __future__ import annotations

import csv
import io
import zipfile
from pathlib import Path

import numpy as np

from .geometry import Streets, shapes
from .network import FROM, KIND_NAMES, KM, TO, Network
from .plan import Plan

URL = "https://github.com/Mustafa-elsherif/masar-cairo"
STAMP = (2027, 1, 1, 0, 0, 0)  # one date inside the archive, so the same plan is the same file


def _clock(minutes: float) -> str:
    s = round(minutes * 60)
    return f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}"


def _degrees(km: np.ndarray) -> list[list[str]]:
    return [[f"{lat:.6f}", f"{lon:.6f}"] for lon, lat in km / KM]


def tables(plan: Plan, today: Network, folder: Path, year: int = 2027) -> dict[str, list[list]]:
    """Every file of the feed as rows, the first being its header."""
    net, freq = plan.net, plan.freq
    ways = shapes(today, folder)
    streets = Streets(today, ways)
    used = np.unique(net.pos_stop)
    out: dict[str, list[list]] = {
        "agency.txt": [
            ["agency_id", "agency_name", "agency_url", "agency_timezone", "agency_lang"],
            ["MASAR", "Masar: a proposed plan, not a running service", URL, "Africa/Cairo", "en"],
        ],
        "feed_info.txt": [
            ["feed_publisher_name", "feed_publisher_url", "feed_lang", "feed_start_date"]
            + ["feed_end_date", "feed_version", "feed_contact_url"],
            ["Masar", URL, "en", f"{year}0101", f"{year}1231", str(year), URL + "/issues"],
        ],
        "attributions.txt": [
            ["attribution_id", "organization_name", "is_producer", "attribution_url"],
            ["1", "Transport for Cairo", "1", "https://transportforcairo.com/"],
        ],
        "calendar.txt": [
            ["service_id", "sunday", "monday", "tuesday", "wednesday", "thursday", "friday"]
            + ["saturday", "start_date", "end_date"],
            ["workday", 1, 1, 1, 1, 1, 0, 0, f"{year}0101", f"{year}1231"],
        ],
        "stops.txt": [["stop_id", "stop_name", "stop_lat", "stop_lon"]]
        + [
            [f"S{s}", net.stop_name[s] or f"Stop {s}", *at]
            for s, at in zip(used, _degrees(net.stop_xy[used]), strict=True)
        ],
        "routes.txt": [["route_id", "agency_id", "route_short_name", "route_long_name"]],
        "trips.txt": [["route_id", "service_id", "trip_id", "direction_id", "shape_id"]],
        "stop_times.txt": [
            ["trip_id", "arrival_time", "departure_time", "stop_id", "stop_sequence"]
        ],
        "frequencies.txt": [["trip_id", "start_time", "end_time", "headway_secs", "exact_times"]],
        "shapes.txt": [["shape_id", "shape_pt_lat", "shape_pt_lon", "shape_pt_sequence"]],
    }
    out["routes.txt"][0] += ["route_type", "route_desc"]
    now = np.zeros(len(net.route_id))
    np.maximum.at(now, today.line_route, today.freq)
    then = np.zeros(len(net.route_id))
    np.maximum.at(then, net.line_route, freq)
    for r, (key, name, kind) in enumerate(
        zip(net.route_id, net.route_name, net.route_kind, strict=True)
    ):
        short = f"M{r - plan.recorded + 1}" if r >= plan.recorded else ""
        type_ = 1 if KIND_NAMES[kind] == "metro" else 3
        was = f"{now[r]:.1f} an hour today" if r < plan.recorded else "new"
        about = f"{KIND_NAMES[kind]}, {then[r]:.1f} an hour planned, {was}"
        out["routes.txt"].append([key, "MASAR", short, name, type_, about])
    seen: dict[int, int] = {}
    for k, route in enumerate(net.line_route):
        here = slice(net.line_ptr[k], net.line_ptr[k + 1])
        stops = net.pos_stop[here]
        at = FROM * 60 + np.r_[0, np.cumsum(net.run[here][:-1])]
        way = seen[int(route)] = seen.get(int(route), -1) + 1
        trip = f"T{k}"
        out["trips.txt"].append([net.route_id[route], "workday", trip, way, trip])
        for i, (s, m) in enumerate(zip(stops, at, strict=True)):
            out["stop_times.txt"].append([trip, _clock(m), _clock(m), f"S{s}", i + 1])
        headway = max(1, round(3600 / freq[k]))
        out["frequencies.txt"].append([trip, _clock(FROM * 60), _clock(TO * 60), headway, 0])
        shape = ways[k] if k < len(ways) else streets.along(stops)
        for i, point in enumerate(_degrees(shape)):
            out["shapes.txt"].append([trip, *point, i + 1])
    return out


def write(plan: Plan, today: Network, folder: Path, path: Path, year: int = 2027) -> Path:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, rows in tables(plan, today, folder, year).items():
            text = io.StringIO()
            csv.writer(text, lineterminator="\n").writerows(rows)
            z.writestr(zipfile.ZipInfo(name, STAMP), text.getvalue(), zipfile.ZIP_DEFLATED)
    return Path(path)
