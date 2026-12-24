import csv
import io
import json
import zipfile
from collections import defaultdict

import numpy as np
import pytest
from conftest import town

from masar import gtfs, work
from masar.assign import assign
from masar.cli import main
from masar.geometry import Streets
from masar.plan import Planner


@pytest.fixture
def folder(tmp_path):
    """A folder with a small town, its riders, and a plan with one new line."""
    net = town(7, lines=10, stops=16)
    net.save(tmp_path / "network.npz")
    q = np.where(np.isfinite(assign(net).cost), 3.0, 0)
    np.savez(tmp_path / "riders.npz", riders=q.astype("f4"))
    p = Planner(net, q)
    p.settle(5)
    plan = p.plan()
    rng = np.random.default_rng(0)
    there = net.pos_stop[: net.line_ptr[1]]
    legs = np.r_[rng.uniform(1, 4, len(there) - 1), 0.0]
    saved = work.dump(plan)
    saved["new"] = [
        {
            "route": "new",
            "kind": "bus",
            "freq": 6.0,
            "level": 1.5,
            "saved": 0.1,
            "stops": [there.tolist(), there[::-1].tolist()],
            "run": [legs.tolist(), np.r_[legs[:-1][::-1], 0.0].tolist()],
        }
    ]
    (tmp_path / "plan.json").write_text(json.dumps(saved), encoding="utf-8")
    return tmp_path


def quiet(*_):
    pass


def test_a_plan_comes_back_as_it_was_saved(folder):
    w = work.Work(folder, quiet)
    plan = w.plan
    again = work.load(w.net, json.loads(json.dumps(work.dump(plan))))
    np.testing.assert_allclose(again.freq, plan.freq, rtol=1e-3)
    assert (again.net.pos_stop == plan.net.pos_stop).all()
    assert plan.recorded == len(w.net.route_id) == len(plan.net.route_id) - 1
    assert plan.freq[-1] == pytest.approx(9.0)  # six an hour, at one and a half times that


def test_settled_passengers_are_kept_until_the_plan_changes(folder):
    said = []
    w = work.Work(folder, lambda *m: said.append(m))
    first = w.settled("plan")
    assert first.waited > 0 and len(said) == 1
    assert work.Work(folder, lambda *m: said.append(m)).settled("plan").total == first.total
    assert len(said) == 1  # read back, not worked out again
    saved = json.loads((folder / "plan.json").read_text())
    saved["new"][0]["level"] = 0.5
    (folder / "plan.json").write_text(json.dumps(saved))
    work.Work(folder, lambda *m: said.append(m)).settled("plan")
    assert len(said) == 2


@pytest.fixture
def feed(folder, monkeypatch):
    def straight(net, _):
        ends = zip(net.line_ptr[:-1], net.line_ptr[1:], strict=True)
        return [net.stop_xy[net.pos_stop[a:b]] for a, b in ends]

    monkeypatch.setattr(gtfs, "shapes", straight)
    path = folder / "plan.zip"
    main(["--folder", str(folder), "gtfs", str(path)])
    with zipfile.ZipFile(path) as z:
        return folder, {
            n: list(csv.DictReader(io.TextIOWrapper(z.open(n), "utf-8"))) for n in z.namelist()
        }


def test_the_feed_holds_the_plan(feed):
    folder, t = feed
    plan = work.Work(folder, quiet).plan
    assert len(t["routes.txt"]) == len(plan.net.route_id)
    assert len(t["trips.txt"]) == len(plan.net.freq)
    headway = {f["trip_id"]: int(f["headway_secs"]) for f in t["frequencies.txt"]}
    for k, f in enumerate(plan.freq):
        assert headway[f"T{k}"] == round(3600 / f)
    assert t["routes.txt"][-1]["route_short_name"] == "M1"
    assert t["routes.txt"][-1]["route_desc"].endswith("new")


def test_everything_in_the_feed_refers_to_something(feed):
    _, t = feed
    ids = {
        n: {r[k] for r in t[f"{n}.txt"]}
        for n, k in {"stops": "stop_id", "routes": "route_id", "shapes": "shape_id"}.items()
    }
    trips = {r["trip_id"] for r in t["trips.txt"]}
    assert {r["route_id"] for r in t["trips.txt"]} == ids["routes"]
    assert {r["shape_id"] for r in t["trips.txt"]} == ids["shapes"]
    assert {r["stop_id"] for r in t["stop_times.txt"]} == ids["stops"]
    assert {r["trip_id"] for r in t["stop_times.txt"]} == trips
    clocks = defaultdict(list)
    for r in t["stop_times.txt"]:
        h, m, s = map(int, r["arrival_time"].split(":"))
        clocks[r["trip_id"]].append(3600 * h + 60 * m + s)
    assert all(np.all(np.diff(c) >= 0) and c[0] == 7 * 3600 for c in clocks.values())


def test_the_same_plan_is_the_same_file(feed, tmp_path):
    folder, _ = feed
    main(["--folder", str(folder), "gtfs", str(tmp_path / "again.zip")])
    assert (tmp_path / "again.zip").read_bytes() == (folder / "plan.zip").read_bytes()


def test_streets_are_found_for_the_new_line(folder):
    w = work.Work(folder, quiet)
    ends = zip(w.net.line_ptr[:-1], w.net.line_ptr[1:], strict=True)
    s = Streets(w.net, [w.net.stop_xy[w.net.pos_stop[a:b]] for a, b in ends])
    stops = w.plan.net.pos_stop[w.plan.net.line_ptr[-2] :]
    assert len(s.along(stops)) == len(stops)
