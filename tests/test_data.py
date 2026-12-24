import csv
import io
import zipfile

import numpy as np
import pytest

from masar import data, equity
from masar.network import Census, _lines, _links


class Reply(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def test_a_changed_file_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(data.urllib.request, "urlopen", lambda *a, **k: Reply(b"something else"))
    with pytest.raises(ValueError, match="refusing"):
        data.fetch(tmp_path, ["metro.zip"])
    assert not list(tmp_path.iterdir())


def feed(path):
    tables = {
        "trips.txt": [
            ["route_id", "service_id", "trip_id", "direction_id"],
            *[["A", "day", f"a{i}", "0"] for i in range(4)],
            ["A", "day", "late", "0"],
            ["A", "holiday", "h", "0"],
            ["B", "day", "b", "1"],
        ],
        "routes.txt": [
            ["route_id", "agency_id", "route_long_name"],
            ["A", "CTA", "One - Three"],
            ["B", "P_O_14", "Three - One"],
        ],
        "stops.txt": [
            ["stop_id", "stop_name", "stop_lat", "stop_lon"],
            ["1", "One", "30", "31.2"],
            ["2", "Two", "30.01", "31.2"],
            ["3", "Three", "30.02", "31.2"],
        ],
    }
    times = [["trip_id", "arrival_time", "departure_time", "stop_id", "stop_sequence"]]

    def trip(name, start, order, legs):
        t = start
        for k, s in enumerate(order):
            t += legs[k - 1] if k else 0
            clock = f"{t // 60:02d}:{t % 60:02d}:00"
            times.append([name, clock, clock, s, str(k + 1)])

    for i in range(4):
        trip(f"a{i}", 7 * 60 + 30 * i, "123", [4, 6])
    trip("late", 9 * 60 + 5, "123", [4, 6])
    trip("h", 8 * 60, "123", [4, 6])
    trip("b", 8 * 60, "321", [5, 5])
    tables["stop_times.txt"] = [times[0], *reversed(times[1:])]  # in no helpful order
    with zipfile.ZipFile(path, "w") as z:
        for name, rows in tables.items():
            text = io.StringIO()
            csv.writer(text).writerows(rows)
            z.writestr(name, text.getvalue())


def test_a_feed_becomes_lines_with_the_right_service_and_times(tmp_path):
    feed(tmp_path / "f.zip")
    lines, place = _lines(tmp_path / "f.zip", {"day"}, 7, 9)
    (one, about), (two, _) = lines
    assert one[0] == "A" and one[1] == ("1", "2", "3") and one[2].tolist() == [4, 6]
    assert one[3] == 2.0  # four departures in two hours; the late and holiday ones left out
    assert two[1] == ("3", "2", "1") and two[3] == 0.5 and about == ("One - Three", "CTA")
    assert np.hypot(*(place["3"][1] - place["1"][1])) == pytest.approx(0.02 * 110.86)


def test_walking_links_know_the_distance():
    a, b = np.zeros((1, 2)), np.array([[0, 0.3], [0.9, 0], [3, 3]])
    ptr, to, minutes = _links(a, b, 1.0)
    assert ptr.tolist() == [0, 2] and sorted(to) == [0, 1]
    assert minutes[list(to).index(0)] == pytest.approx(0.3 * 1.3 / 4.5 * 60)


def test_fifths_hold_equal_numbers_and_rank_by_what_is_lacking():
    n = 200
    rng = np.random.default_rng(0)
    people, lack = rng.uniform(100, 900, n), np.linspace(0, 1, n)
    names = np.array([""] * n)
    c = Census(names, names, names, names, people, lack, lack**2, lack / 2, [])
    score = equity.lacking(c)
    fifth = equity.fifths(score, people)
    assert (np.diff(score) >= 0).all() and fifth[0] == 0 and fifth[-1] == 4
    held = np.bincount(fifth, people) / people.sum()
    assert np.allclose(held, 0.2, atol=0.01)
