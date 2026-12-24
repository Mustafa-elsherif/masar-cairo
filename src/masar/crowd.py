"""Full vehicles: what people see at the stop when there is no room on board.

A line's service at a place shrinks as the vehicles arriving there fill up:

    seen = frequency x (1 - z^4),   z = passengers on board when leaving / places

so a half-full line is hardly affected and a packed one almost disappears. Passengers then
wait longer, walk further or take another line, which changes who is on board. The balance
is found by the method of successive averages (as in Cepeda, Cominetti and Florian, 2006).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .assign import Result, Taste, assign

POWER = 4
LEAST = 0.02  # some vehicle always has a place in the end


def seen(net, freq: np.ndarray, through: np.ndarray, boarded: np.ndarray):
    """Vehicles an hour that can be boarded at each place, and how much one more an hour on
    the line would add to that."""
    line = net.line_of
    room = (freq * net.seats[net.line_route])[line]
    z = np.minimum((through + boarded) / np.maximum(room, 1e-9), 1) ** POWER
    return freq[line] * np.maximum(1 - z, LEAST), 1 + (POWER - 1) * z


@dataclass
class Balance:
    result: Result
    through: np.ndarray
    boarded: np.ndarray
    seen: np.ndarray
    slope: np.ndarray
    gap: float  # mean change in what is seen over the last step, as a share

    def line_grad(self, net) -> np.ndarray:
        """Change in the total for one more vehicle an hour on each line, crowding included."""
        return np.bincount(net.line_of, self.result.grad * self.slope, len(net.freq))


def balance(
    net,
    freq,
    demand,
    taste: Taste | None = None,
    rounds: int = 30,
    start=None,
    costs: bool = False,
    stops: bool = False,
) -> Balance:
    """Settle passengers and crowding. start is an earlier Balance on the same network."""
    freq = np.asarray(freq, float)
    if start is None:
        through, boarded = np.zeros(len(net.pos_stop)), np.zeros(len(net.pos_stop))
        count = 0
    else:
        through, boarded, count = start.through.copy(), start.boarded.copy(), 3
    now, slope = seen(net, freq, through, boarded)
    gap = np.inf
    for k in range(rounds):
        last = k == rounds - 1
        r = assign(net, now, demand, taste, costs=costs and last, stops=stops and last)
        step = 1 / (count + k + 1)
        through += step * (r.through - through)
        boarded += step * (r.boarded - boarded)
        if last:
            break
        new, slope = seen(net, freq, through, boarded)
        gap = float(np.abs(new - now).sum() / now.sum())
        now = new
    return Balance(r, through, boarded, now, slope, gap)
