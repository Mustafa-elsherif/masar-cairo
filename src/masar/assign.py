"""How people ride: optimal strategies (Spiess and Florian, 1989), written for speed.

Nobody in Cairo waits for "the 7:40". They wait at the stop and take the first vehicle that
is worth taking. An optimal strategy is exactly that: at each stop, a set of lines worth
boarding, chosen so the expected journey is shortest. Its cost has a derivative with respect
to every line's frequency, which is what the planner in plan.py climbs.

Frequency is given for each place in each line, not for the line: when a microbus arrives
full, the people at that stop see fewer of them (see crowd.py).

For each destination, labels are settled outwards from it in order of cost, then passengers
are sent back through the labels. All times are minutes; frequencies are vehicles an hour.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numba import njit, prange


@dataclass(frozen=True)
class Taste:
    """How a minute feels. Values in the range transit planners commonly use."""

    wait: float = 2.0
    walk: float = 2.0
    board: float = 5.0  # minutes added for each boarding


@njit(cache=True)
def _push(key, node, size, k, n):
    i = size
    while i > 0:
        up = (i - 1) >> 1
        if key[up] <= k:
            break
        key[i], node[i] = key[up], node[up]
        i = up
    key[i], node[i] = k, n
    return size + 1


@njit(cache=True)
def _pop(key, node, size):
    k, n = key[0], node[0]
    size -= 1
    lk, ln = key[size], node[size]
    i = 0
    while True:
        c = 2 * i + 1
        if c >= size:
            break
        if c + 1 < size and key[c + 1] < key[c]:
            c += 1
        if key[c] >= lk:
            break
        key[i], node[i] = key[c], node[c]
        i = c
    key[i], node[i] = lk, ln
    return k, n, size


@njit(cache=True)
def _labels(
    eg_stop,
    eg_min,
    freq,
    pos_stop,
    run,
    first,
    sp_ptr,
    sp_pos,
    wk_ptr,
    wk_to,
    wk_min,
    wait,
    walk,
    board,
    lab,
    wlab,
    to,
    on,
    off,
    sumf,
    sumv,
    inset,
    val,
    order,
    done,
    key,
    node,
    real,
    real_on,
    real_val,
    sumr,
):
    """Settle every stop and every place in a line, outwards from one destination.

    Nodes: 0..S-1 stops, then S..S+P-1 being on board at a place in a line, then P boarding
    events, one for each place where a line can be boarded. The real_ arrays carry plain
    minutes along the same choices."""
    S, P = len(lab), len(pos_stop)
    lab[:] = np.inf
    wlab[:] = np.inf
    to[:] = -1
    on[:] = np.inf
    off[:] = False
    sumf[:] = 0
    sumv[:] = 0
    sumr[:] = 0
    inset[:] = False
    done[:] = False
    size = n = 0
    for i in range(len(eg_stop)):
        s, c = eg_stop[i], walk * eg_min[i]
        if c < wlab[s]:
            wlab[s] = lab[s] = c
            real[s] = eg_min[i]
            size = _push(key, node, size, c, s)
    while size:
        k, x, size = _pop(key, node, size)
        if x < S:
            if done[x] or k > lab[x]:
                continue
            done[x] = True
            order[n] = x
            n += 1
            if wlab[x] > lab[x]:
                real[x] = (60 + sumr[x]) / sumf[x]
            for i in range(wk_ptr[x], wk_ptr[x + 1]):
                y, c = wk_to[i], k + walk * wk_min[i]
                if not done[y] and c < wlab[y]:
                    wlab[y], to[y] = c, x
                    real[y] = real[x] + wk_min[i]
                    if c < lab[y]:
                        lab[y] = c
                        size = _push(key, node, size, c, y)
            for i in range(sp_ptr[x], sp_ptr[x + 1]):
                p = sp_pos[i]
                if not first[p] and k < on[p]:
                    on[p], off[p] = k, True
                    real_on[p] = real[x]
                    size = _push(key, node, size, k, S + p)
        elif x < S + P:
            p = x - S
            if done[x] or k > on[p]:
                continue
            done[x] = True
            order[n] = x
            n += 1
            q = p - 1  # ride from the place before: boarding there, or already on board
            c = k + run[q]
            if freq[q] > 0:
                val[q] = c + board
                real_val[q] = real_on[p] + run[q]
                size = _push(key, node, size, val[q], S + P + q)
            if not first[q] and c < on[q]:
                on[q], off[q] = c, False
                real_on[q] = real_on[p] + run[q]
                size = _push(key, node, size, c, S + q)
        else:
            p = x - S - P
            s = pos_stop[p]
            if done[s] or (sumf[s] > 0 and k >= (60 * wait + sumv[s]) / sumf[s]):
                continue
            f = freq[p]
            sumf[s] += f
            sumv[s] += f * k
            sumr[s] += f * real_val[p]
            inset[p] = True
            c = (60 * wait + sumv[s]) / sumf[s]
            if c < lab[s]:
                lab[s] = c
                size = _push(key, node, size, c, s)
    return n


@njit(cache=True)
def _reach(ac_ptr, ac_stop, ac_min, lab, real, walk, direct, cost, via, minutes):
    """Each home's cheapest way in: a stop within walking distance, or on foot all the way."""
    for h in range(len(ac_ptr) - 1):
        best, b = walk * direct[h], -1
        for i in range(ac_ptr[h], ac_ptr[h + 1]):
            c = walk * ac_min[i] + lab[ac_stop[i]]
            if c < best:
                best, b = c, i
        cost[h], via[h] = best, b
        minutes[h] = direct[h] if b < 0 else ac_min[b] + real[ac_stop[b]]


@njit(cache=True)
def _send(
    n,
    order,
    riders,
    on_board,
    lab,
    wlab,
    to,
    off,
    sumf,
    inset,
    val,
    freq,
    pos_stop,
    run,
    sp_ptr,
    sp_pos,
    wk_ptr,
    wk_to,
    wk_min,
    through,
    boarded,
    grad,
    waited,
    walked,
    rode,
    boards,
):
    """Send passengers from the dearest labels to the cheapest, adding up what they meet."""
    S = len(lab)
    for j in range(n - 1, -1, -1):
        x = order[j]
        if x < S:
            v = riders[x]
            if v <= 0:
                continue
            if wlab[x] <= lab[x]:  # on foot from here
                y = to[x]
                if y >= 0:
                    riders[y] += v
                    for i in range(wk_ptr[y], wk_ptr[y + 1]):
                        if wk_to[i] == x:
                            walked[0] += v * wk_min[i]
                            break
                continue
            waited[0] += v * 60 / sumf[x]
            boards[0] += v
            for i in range(sp_ptr[x], sp_ptr[x + 1]):
                p = sp_pos[i]
                if inset[p]:
                    share = v * freq[p] / sumf[x]
                    on_board[p + 1] += share
                    boarded[p] += share
                    rode[0] += share * run[p]
                    grad[p] += v * (val[p] - lab[x]) / sumf[x]
        else:
            p = x - S
            v = on_board[p]
            if v <= 0:
                continue
            if off[p]:
                riders[pos_stop[p]] += v
            else:
                on_board[p + 1] += v
                through[p] += v
                rode[0] += v * run[p]


@njit(parallel=True, cache=True)
def _all(
    eg_ptr,
    eg_stop,
    eg_min,
    direct,
    demand,
    freq,
    pos_stop,
    run,
    first,
    sp_ptr,
    sp_pos,
    wk_ptr,
    wk_to,
    wk_min,
    ac_ptr,
    ac_stop,
    ac_min,
    wait,
    walk,
    board,
    cost,
    minutes_out,
    lab_out,
    sumf_out,
    at_out,
    threads,
):
    D, H, S, P = len(eg_ptr) - 1, len(ac_ptr) - 1, len(sp_ptr) - 1, len(pos_stop)
    through, boarded = np.zeros((threads, P)), np.zeros((threads, P))
    grad, totals = np.zeros((threads, P)), np.zeros((threads, 5))
    for w in prange(threads):
        lab, wlab, sumf, sumv = np.empty(S), np.empty(S), np.empty(S), np.empty(S)
        to, on, off = np.empty(S, np.int64), np.empty(P), np.empty(P, np.bool_)
        inset, val, done = np.empty(P, np.bool_), np.empty(P), np.empty(S + 2 * P, np.bool_)
        order = np.empty(S + P, np.int64)
        room = 8 * (S + P) + 4 * len(wk_to)
        key, node = np.empty(room), np.empty(room, np.int64)
        c, via, minutes = np.empty(H), np.empty(H, np.int64), np.empty(H)
        real, sumr = np.empty(S), np.empty(S)
        real_on, real_val = np.empty(P), np.empty(P)
        riders, on_board = np.empty(S), np.empty(P + 1)
        waited, walked, rode, boards = np.zeros(1), np.zeros(1), np.zeros(1), np.zeros(1)
        for d in range(w, D, threads):
            a, b = eg_ptr[d], eg_ptr[d + 1]
            n = _labels(
                eg_stop[a:b],
                eg_min[a:b],
                freq,
                pos_stop,
                run,
                first,
                sp_ptr,
                sp_pos,
                wk_ptr,
                wk_to,
                wk_min,
                wait,
                walk,
                board,
                lab,
                wlab,
                to,
                on,
                off,
                sumf,
                sumv,
                inset,
                val,
                order,
                done,
                key,
                node,
                real,
                real_on,
                real_val,
                sumr,
            )
            _reach(ac_ptr, ac_stop, ac_min, lab, real, walk, direct[d], c, via, minutes)
            if cost.shape[0]:
                cost[d] = c
                minutes_out[d] = minutes
            if not demand.shape[0]:
                continue
            riders[:] = 0
            on_board[:] = 0
            for h in range(H):
                q = demand[d, h]
                if q > 0:
                    if via[h] >= 0:
                        riders[ac_stop[via[h]]] += q
                        walked[0] += q * ac_min[via[h]]
                    else:
                        walked[0] += q * direct[d, h]
                    totals[w, 4] += q * c[h]
            _send(
                n,
                order,
                riders,
                on_board,
                lab,
                wlab,
                to,
                off,
                sumf,
                inset,
                val,
                freq,
                pos_stop,
                run,
                sp_ptr,
                sp_pos,
                wk_ptr,
                wk_to,
                wk_min,
                through[w],
                boarded[w],
                grad[w],
                waited,
                walked,
                rode,
                boards,
            )
            for i in range(a, b):  # and the walk from the last stop
                s = eg_stop[i]
                if to[s] < 0 and wlab[s] <= lab[s]:
                    walked[0] += riders[s] * eg_min[i]
            if lab_out.shape[0]:
                lab_out[d] = lab
                at_out[d] = riders
                for s in range(S):
                    sumf_out[d, s] = 0 if wlab[s] <= lab[s] else sumf[s]
        totals[w, 0], totals[w, 1] = waited[0], walked[0]
        totals[w, 2], totals[w, 3] = rode[0], boards[0]
    return through, boarded, grad, totals


@dataclass
class Result:
    cost: np.ndarray  # weighted minutes, job centre by home
    minutes: np.ndarray  # and plain ones
    through: np.ndarray  # passengers an hour staying on board at each place in each line
    boarded: np.ndarray  # and getting on there
    grad: np.ndarray  # change in the total for one more vehicle an hour seen at each place
    total: float  # weighted minutes of everyone
    waited: float  # real minutes, all passengers
    walked: float
    rode: float
    boardings: float
    labels: np.ndarray  # weighted minutes from each stop to each job centre
    pull: np.ndarray  # combined frequency of the lines worth taking there
    riders: np.ndarray  # passengers through each stop toward each job centre


def assign(
    net,
    seen=None,
    demand=None,
    taste: Taste | None = None,
    costs: bool = False,
    stops: bool = False,
    threads: int = 0,
) -> Result:
    """Route every passenger. seen is the vehicles an hour that can be boarded at each place;
    demand is people an hour, job centre by home. Without demand only costs are worked out."""
    from numba import get_num_threads

    t = taste or Taste()
    f = np.asarray(net.freq[net.line_of] if seen is None else seen, float)
    D, H, S = len(net.jobs), len(net.people), len(net.stop_xy)
    q = np.zeros((0, 0)) if demand is None else np.asarray(demand, float)
    cost = np.zeros((D if costs or demand is None else 0, H))
    minutes = np.zeros_like(cost)
    shape = (D, S) if stops else (0, 0)
    lab, pull, at = (np.zeros(shape, np.float32) for _ in range(3))
    n = min(threads or get_num_threads(), D)
    through, boarded, grad, totals = _all(
        net.eg_ptr,
        net.eg_stop,
        net.eg_min,
        net.direct,
        q,
        f,
        net.pos_stop,
        net.run,
        net.first,
        net.sp_ptr,
        net.sp_pos,
        net.wk_ptr,
        net.wk_to,
        net.wk_min,
        net.ac_ptr,
        net.ac_stop,
        net.ac_min,
        t.wait,
        t.walk,
        t.board,
        cost,
        minutes,
        lab,
        pull,
        at,
        n,
    )
    w = totals.sum(0)
    return Result(
        cost,
        minutes,
        through.sum(0),
        boarded.sum(0),
        grad.sum(0),
        w[4],
        w[0],
        w[1],
        w[2],
        w[3],
        lab,
        pull,
        at,
    )
