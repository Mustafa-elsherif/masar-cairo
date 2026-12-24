import numpy as np
import pytest

from masar.network import KIND_NAMES, Network, _links


def town(seed=0, lines=6, stops=12, homes=8, jobs=3, both=True) -> Network:
    """A small made-up town with random lines, for checking the arithmetic."""
    rng = np.random.default_rng(seed)
    stop_xy = rng.uniform(0, 6, (stops, 2))
    home_xy, job_xy = rng.uniform(0, 6, (homes, 2)), rng.uniform(0, 6, (jobs, 2))
    pos, run, ptr, freq, route = [], [], [0], [], []
    for r in range(lines):
        path = rng.choice(stops, rng.integers(3, 7), replace=False)
        for way in (path, path[::-1])[: 2 if both else 1]:
            legs = np.hypot(*(stop_xy[way[1:]] - stop_xy[way[:-1]]).T) * 3 + 0.5
            pos.append(way)
            run.append(np.r_[legs, 0.0])
            ptr.append(ptr[-1] + len(way))
            freq.append(rng.uniform(2, 12))
            route.append(r)
    freq, route = np.array(freq), np.array(route)
    minutes = np.array([r.sum() for r in run])
    kind = rng.integers(0, 2, lines) * 4  # microbuses and buses
    wk, ac = _links(stop_xy, stop_xy, 1.0), _links(home_xy, stop_xy, 2.0)
    eg = _links(job_xy, stop_xy, 2.0)
    own = np.repeat(np.arange(stops), np.diff(wk[0])) == wk[1]
    gap = np.hypot(*(job_xy[:, None] - home_xy[None]).transpose(2, 0, 1))
    return Network(
        freq=freq,
        line_route=route,
        line_ptr=np.array(ptr),
        pos_stop=np.concatenate(pos),
        run=np.concatenate(run),
        route_id=np.array([f"r{i}" for i in range(lines)]),
        route_name=np.array([f"route {i}" for i in range(lines)]),
        route_kind=kind,
        vehicles=np.bincount(route, freq * minutes / 60, lines),
        seats=np.where(kind == 0, 14.0, 80.0),
        stop_xy=stop_xy,
        stop_name=np.array([f"stop {i}" for i in range(stops)]),
        wk_ptr=np.concatenate([[0], np.cumsum(np.diff(wk[0]) - 1)]),
        wk_to=wk[1][~own],
        wk_min=wk[2][~own],
        home_xy=home_xy,
        people=rng.uniform(100, 900, homes),
        home_area=np.zeros(homes, int),
        ac_ptr=ac[0],
        ac_stop=ac[1],
        ac_min=ac[2],
        job_xy=job_xy,
        jobs=rng.uniform(100, 900, jobs),
        job_name=np.array([f"job {i}" for i in range(jobs)]),
        eg_ptr=eg[0],
        eg_stop=eg[1],
        eg_min=eg[2],
        direct=np.where(gap < 1.5, gap * 1.3 / 4.5 * 60, np.inf),
    )


@pytest.fixture
def small() -> Network:
    return town()


assert KIND_NAMES[4] == "bus"
