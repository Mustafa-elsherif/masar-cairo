import json

import numpy as np
import pytest

from masar import work
from masar.cli import main
from masar.network import Census


@pytest.fixture
def city(folder, monkeypatch):
    """The small town, all of it one census area."""
    n = np.array(["حلوان"]), np.array(["Helwan"]), np.array(["قسم حلوان"]), np.array(["Cairo"])
    one = np.ones(1)
    monkeypatch.setattr(work.Work, "census", Census(*n, one * 900, one, one, one, []))
    return ["--folder", str(folder)]


def test_a_trip_is_told_today_and_with_the_plan(city, capsys):
    assert main([*city, "trip", "Helwan", "حلوان"]) == 0
    told = capsys.readouterr().out
    assert "Today:" in told and "With the plan:" in told
    assert "home" not in told  # places are named, not called "home" and "work"


def test_an_area_is_described(city, capsys):
    assert main([*city, "area", "Helwan"]) == 0
    told = capsys.readouterr().out
    assert "900 people" in told and "of jobs within an hour" in told


def test_answers_can_be_read_by_programs(city, capsys):
    main([*city, "area", "Helwan", "--json"])
    answer = json.loads(capsys.readouterr().out)
    assert answer["area"]["ar"] == "حلوان، حلوان"
    assert 0 <= answer["plan"]["jobs_within_an_hour"] <= 1


def test_an_unknown_place_is_an_error_not_a_guess(city, capsys):
    assert main([*city, "trip", "Atlantis", "Helwan"]) == 2
    assert "Atlantis" in capsys.readouterr().err
