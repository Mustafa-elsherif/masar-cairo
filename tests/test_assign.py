import numpy as np
import pytest
from conftest import town
from scipy.optimize import linprog

from masar.assign import Taste, assign


def by_linear_program(net, d, h, taste, freq):
    """The cost of getting from home h to job centre d, from Spiess and Florian's linear
    program: spread one person over all arcs, waiting at least as long as each boarding
    needs."""
    S, P = len(net.stop_xy), len(net.pos_stop)
    home, goal = S + P, S + P + 1  # nodes: stops, being on board on arrival at a place, ends
    arcs = []  # from, to, cost, frequency or None
    for p in range(P):
        if not net.first[p]:
            arcs.append((S + p, net.pos_stop[p], 0.0, None))
        if p + 1 < P and not net.first[p + 1]:
            arcs.append((net.pos_stop[p], S + p + 1, net.run[p] + taste.board, freq[p]))
            if not net.first[p]:
                arcs.append((S + p, S + p + 1, net.run[p], None))
    for s in range(S):
        for i in range(net.wk_ptr[s], net.wk_ptr[s + 1]):
            arcs.append((s, net.wk_to[i], taste.walk * net.wk_min[i], None))
    for i in range(net.ac_ptr[h], net.ac_ptr[h + 1]):
        arcs.append((home, net.ac_stop[i], taste.walk * net.ac_min[i], None))
    for i in range(net.eg_ptr[d], net.eg_ptr[d + 1]):
        arcs.append((net.eg_stop[i], goal, taste.walk * net.eg_min[i], None))
    if np.isfinite(net.direct[d, h]):
        arcs.append((home, goal, taste.walk * net.direct[d, h], None))
    n, A = goal + 1, len(arcs)
    cost = np.r_[[a[2] for a in arcs], np.full(S, 60 * taste.wait)]  # hours waited at each stop
    flow = np.zeros((n, A + S))
    for i, (a, b, _, _) in enumerate(arcs):
        flow[a, i] += 1
        flow[b, i] -= 1
    supply = np.zeros(n)
    supply[home], supply[goal] = 1, -1
    limit = []
    for i, (a, _, _, f) in enumerate(arcs):
        if f is not None:
            row = np.zeros(A + S)
            row[i], row[A + a] = 1, -f
            limit.append(row)
    r = linprog(cost, A_ub=np.array(limit), b_ub=np.zeros(len(limit)), A_eq=flow, b_eq=supply)
    return r.fun if r.status == 0 else np.inf


@pytest.mark.parametrize("seed", range(6))
def test_costs_match_the_linear_program(seed):
    net, taste = town(seed), Taste()
    seen = net.freq[net.line_of] * np.random.default_rng(seed).uniform(0.3, 1, len(net.pos_stop))
    r = assign(net, seen, taste=taste)
    for d in range(len(net.jobs)):
        for h in range(len(net.people)):
            want = by_linear_program(net, d, h, taste, seen)
            assert (
                r.cost[d, h] == pytest.approx(want, abs=1e-6)
                or np.isinf([want, r.cost[d, h]]).all()
            )


def reachable(net):
    q = np.random.default_rng(1).uniform(1, 9, (len(net.jobs), len(net.people)))
    return np.where(np.isfinite(assign(net).cost), q, 0)


def test_everyone_arrives_and_the_minutes_add_up(small):
    q = reachable(small)
    r = assign(small, demand=q, costs=True)
    used = q > 0
    assert r.total == pytest.approx((q * np.where(used, r.cost, 0)).sum())
    assert r.waited + r.walked + r.rode == pytest.approx((q * np.where(used, r.minutes, 0)).sum())
    taste = Taste()
    assert r.total == pytest.approx(
        taste.wait * r.waited + taste.walk * r.walked + r.rode + taste.board * r.boardings
    )
    assert r.boarded.sum() == pytest.approx(r.boardings)


def test_the_slope_is_what_a_little_more_service_really_saves(small):
    q = reachable(small)
    seen = small.freq[small.line_of].copy()
    r = assign(small, seen, q)
    assert (r.grad <= 1e-9).all()
    for p in np.argsort(r.grad)[:5]:
        more = seen.copy()
        more[p] += 1e-4
        assert (assign(small, more, q).total - r.total) / 1e-4 == pytest.approx(r.grad[p], rel=1e-3)


def test_threads_do_not_change_the_answer(small):
    q = reachable(small)
    one, two = (assign(small, demand=q, threads=k) for k in (1, 2))
    assert one.total == pytest.approx(two.total) and np.allclose(one.boarded, two.boarded)
