import numpy as np
import pytest
from conftest import town

from masar.assign import assign
from masar.crowd import LEAST, balance, seen


def riders(net, scale):
    q = np.full((len(net.jobs), len(net.people)), scale)
    return np.where(np.isfinite(assign(net).cost), q, 0)


def test_service_fades_as_vehicles_fill():
    net = town(2)
    room = (net.freq * net.seats[net.line_route])[net.line_of]
    none = np.zeros(len(room))
    levels = [seen(net, net.freq, none, room * share)[0].sum() for share in (0, 0.5, 0.9, 1, 3)]
    assert levels[0] == pytest.approx(net.freq[net.line_of].sum())
    assert levels[1] > 0.9 * levels[0] > levels[2] > levels[3]
    assert levels[3] == pytest.approx(levels[4]) == pytest.approx(LEAST * levels[0])


def test_the_slope_of_service_matches_a_small_change():
    net = town(3)
    rng = np.random.default_rng(0)
    load = (
        rng.uniform(0, 0.95, len(net.pos_stop))
        * (net.freq * net.seats[net.line_route])[net.line_of]
    )
    now, slope = seen(net, net.freq, load, 0 * load)
    more, _ = seen(net, net.freq + 1e-5, load, 0 * load)
    assert np.allclose((more - now) / 1e-5, slope, rtol=1e-3)


def test_crowding_costs_time_and_settles():
    net = town(4)
    light, heavy = (balance(net, net.freq, riders(net, s), rounds=60) for s in (0.01, 12.0))
    each = [b.result.total / riders(net, s).sum() for b, s in ((light, 0.01), (heavy, 12.0))]
    assert each[1] > each[0] and heavy.gap < 0.02


def test_more_vehicles_help_a_crowded_town():
    net = town(5)
    q = riders(net, 10.0)
    assert balance(net, net.freq * 1.5, q).result.total < balance(net, net.freq, q).result.total
