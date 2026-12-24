import numpy as np
from conftest import town

from masar.geometry import Streets, cut


def test_a_cut_finds_each_stop_and_never_goes_back():
    s = np.linspace(0, 10, 201)
    # out along y = 0 and back along y = 0.2, as the two sides of an avenue
    shape = np.r_[np.column_stack([s, 0 * s]), np.column_stack([s[::-1], 0 * s + 0.2])]
    stops = np.array([[1, 0.02], [5, -0.03], [9, 0.1], [5, 0.25], [1, 0.18]])
    at = cut(shape, stops)
    assert (np.diff(at) > 0).all()
    assert np.hypot(*(shape[at] - stops).T).max() < 0.11
    assert (shape[at[3:], 1] == 0.2).all()  # the way back, not the nearer way out


def test_the_cut_is_the_best_of_all_that_keep_order():
    rng = np.random.default_rng(3)
    for _ in range(20):
        shape, stops = rng.uniform(0, 5, (9, 2)), rng.uniform(0, 5, (3, 2))
        gap = ((stops[:, None] - shape[None]) ** 2).sum(2)
        best = min(
            gap[0, a] + gap[1, b] + gap[2, c]
            for a in range(9)
            for b in range(a, 9)
            for c in range(b, 9)
        )
        at = cut(shape, stops)
        assert (np.diff(at) >= 0).all()
        np.testing.assert_allclose(gap[np.arange(3), at].sum(), best)


def test_a_new_line_follows_the_streets_of_the_recorded_ones():
    net = town(2)
    ways = [
        net.stop_xy[net.pos_stop[a:b]]
        for a, b in zip(net.line_ptr[:-1], net.line_ptr[1:], strict=True)
    ]
    streets = Streets(net, ways)
    stops = net.pos_stop[net.line_ptr[3] : net.line_ptr[4]]
    way = streets.along(stops)
    np.testing.assert_allclose(way[[0, -1]], net.stop_xy[stops[[0, -1]]])
    assert len(way) == len(stops)
