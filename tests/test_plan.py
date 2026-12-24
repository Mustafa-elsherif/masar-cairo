from dataclasses import replace

import numpy as np
import pytest
from conftest import town

from masar.assign import Taste, assign
from masar.lines import Candidates, Offer, _price, with_line
from masar.plan import KEEP, MOST, TOP, Planner, _share


def riders(net, scale=4.0):
    q = np.full((len(net.jobs), len(net.people)), scale)
    return np.where(np.isfinite(assign(net).cost), q, 0)


def test_the_fleet_is_never_exceeded_and_no_route_is_gutted():
    net = town(7, lines=10, stops=16)
    p = Planner(net, riders(net))
    first = p.settle(1).total
    last = p.settle(40).total
    assert last < first
    for kind in (0, 4):
        m = net.route_kind == kind
        used = (net.vehicles[m] * p.level[m]).sum()
        assert used == pytest.approx(net.vehicles[m].sum(), rel=1e-6)
    assert (p.level >= KEEP - 1e-9).all() and (p.level <= MOST + 1e-9).all()


def test_sharing_meets_the_total_within_limits():
    x = _share(np.array([1.0, 5, 20]), np.array([2.0, 3, 1]), np.full(3, 0.5), np.full(3, 3), 9.0)
    assert (x * [2, 3, 1]).sum() == pytest.approx(9) and x[0] < x[1] <= x[2]


def one_candidate(net, there):
    """A line there and back over the given stops, five minutes a leg."""
    n = len(there)
    leg = np.r_[np.full(n - 1, 5.0), 0.0]
    stop = np.r_[there, there[::-1]]
    return Candidates(np.array([0, n, 2 * n]), stop, np.r_[leg, leg], np.array([10.0 * (n - 1)]))


def test_the_price_of_a_line_is_what_it_first_saves():
    """For a line with very little service, the price must equal the real change in the total."""
    net, taste = town(8), Taste()
    q = riders(net)
    r = assign(net, demand=q, taste=taste, stops=True)
    busy = np.argsort(-r.riders.sum(0))[:3]
    c, freq = one_candidate(net, busy), 1e-4
    saved, _ = _price(
        c.ptr, c.stop, c.run, r.labels, r.pull, r.riders, np.array([freq]), taste.board
    )
    longer = with_line(net, c, Offer(0, 0, freq, 0.0, 0.0), 14.0)
    real = r.total - assign(longer, demand=q, taste=taste).total
    assert real > 0 and saved.sum() == pytest.approx(real, rel=1e-3)


def test_a_new_line_runs_both_ways_and_keeps_the_old_ones():
    net = town(9)
    c = one_candidate(net, np.array([0, 3, 5, 7]))
    new = with_line(net, c, Offer(0, 0, 6.0, 3.0, 1.0), 14.0)
    assert len(new.freq) == len(net.freq) + 2 and len(new.route_id) == len(net.route_id) + 1
    a, b = new.line_ptr[-3], new.line_ptr[-2]
    assert new.pos_stop[a:b].tolist() == [0, 3, 5, 7] and new.pos_stop[b:].tolist() == [7, 5, 3, 0]
    assert (
        new.first.sum() == len(new.freq)
        and (new.pos_stop[: len(net.pos_stop)] == net.pos_stop).all()
    )
    assert new.route_name[-1] == "stop 0 - stop 7"


def test_adding_lines_never_adds_vehicles():
    net = town(10, lines=12, stops=30, homes=30, jobs=5)
    net = replace(net, run=net.run * 4)  # long enough for the planner's shortest line
    p = Planner(net, riders(net, 3.0))
    p.settle(20)
    p.add_lines(2)
    for kind in (0, 4):
        m = p.net.route_kind == kind
        assert (p.net.vehicles[m] * p.level[m]).sum() == pytest.approx(p.fleet[kind], rel=1e-6)
    assert all(h["saved"] > 0 for h in p.history)


def test_no_route_runs_more_often_than_the_busiest_does_today():
    net = town(7, lines=10, stops=16)
    net = replace(net, freq=np.where(net.line_route == 3, 40.0, net.freq * 6))
    p = Planner(net, riders(net, 30.0))
    p.settle(30)
    busiest = (net.freq * p.level[net.line_route]).max()
    assert busiest <= max(TOP, net.freq.max()) + 1e-6
    assert (p.level <= MOST + 1e-9).all()


def test_a_gentler_plan_takes_less_from_each_route():
    net = town(7, lines=10, stops=16)
    bold = Planner(net, riders(net))
    bold.settle(30)
    assert bold.level.min() < 0.6
    gentle = Planner(net, riders(net), keep=0.9)
    gentle.resume(bold.plan())
    gentle.settle(30)
    assert gentle.level.min() >= 0.9 - 1e-9
    for kind in (0, 4):
        m = net.route_kind == kind
        used = (net.vehicles[m] * gentle.level[m]).sum()
        assert used == pytest.approx(net.vehicles[m].sum(), rel=1e-6)
