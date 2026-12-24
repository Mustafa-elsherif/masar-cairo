import numpy as np
import pytest
from conftest import town

from masar.assign import assign
from masar.crowd import seen
from masar.journey import journey


@pytest.mark.parametrize("seed", range(6))
def test_a_journey_takes_the_minutes_the_assignment_says(seed):
    net = town(seed)
    now, _ = seen(net, net.freq, *np.zeros((2, len(net.pos_stop))))
    r = assign(net, now)
    for d in range(len(net.jobs)):
        for h in range(len(net.people)):
            j = journey(net, now, h, d)
            if j is None:
                assert not np.isfinite(r.minutes[d, h])
                continue
            assert j.minutes == pytest.approx(r.minutes[d, h])
            assert j.legs[0].start == "home"
            assert j.legs[-1].end == "work"
            if all(leg.share == pytest.approx(1) for leg in j.legs):
                told = sum(leg.minutes + leg.wait for leg in j.legs)
                assert told == pytest.approx(j.minutes)


def test_legs_join_up():
    net = town(4)
    now, _ = seen(net, net.freq, *np.zeros((2, len(net.pos_stop))))
    for h in range(len(net.people)):
        j = journey(net, now, h, 0)
        if j:
            for a, b in zip(j.legs[:-1], j.legs[1:], strict=True):
                assert a.end == b.start
