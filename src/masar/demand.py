"""Who travels where in the morning: homes to jobs, fitted to a survey of Cairo's riders.

No count of trips between every two places is public, so trips are modelled: people go to
jobs, less often the longer the journey (a gravity model). Two things tie it to the ground.

* How quickly trips thin out with distance, and how much people mind changing vehicles, are
  set so the model's journeys match the World Bank's survey of 1,534 public transport users
  in Cairo in early 2021: a median of 52 minutes for women and 60 for men, in 1.6 and 1.8
  vehicles (Alam and Bagnoli, 2023, p. 41).
* The survey of lines did not record every microbus. People whom the recorded vehicles could
  not possibly carry are taken to ride the unrecorded ones, and are left out. What remains is
  the riders today's recorded network does carry, and any plan must carry the same people.
"""

from __future__ import annotations

import numpy as np

from .assign import Taste, assign
from .crowd import seen

SURVEY = {"minutes": 56.0, "vehicles": 1.7}  # the middle of women's and men's figures
DECAY = 0.018  # gives a median of 55 minutes and 1.73 vehicles; see docs/evaluation.md
WANTED = 300_000  # people an hour before leaving out those the recorded vehicles cannot carry
PATIENCE = 40.0  # weighted minutes of crowding after which a rider is left to other vehicles
SHARP = 0.1


def gravity(net, cost: np.ndarray, decay: float, jobs: np.ndarray | None = None) -> np.ndarray:
    """Share of all trips between each job centre and home. jobs may be any other pull."""
    finite = np.isfinite(cost)
    pull = np.where(
        finite,
        (net.jobs if jobs is None else jobs)[:, None] * np.exp(-decay * np.where(finite, cost, 0)),
        0,
    )
    total = pull.sum(0)
    share = np.divide(pull, total, out=np.zeros_like(pull), where=total > 0) * net.people
    return share / share.sum()


def carried(
    net, wanted: np.ndarray, empty: np.ndarray, taste: Taste, rounds: int = 40
) -> np.ndarray:
    """The part of the wanted trips that today's vehicles have room for."""
    ok = np.isfinite(empty)
    limit = np.where(ok, empty, 0) + PATIENCE
    now, _ = seen(net, net.freq, *np.zeros((2, len(net.pos_stop))))
    through = boarded = np.zeros(len(net.pos_stop))
    q = wanted * ok
    for k in range(rounds):
        r = assign(net, now, q, taste, costs=True)
        step = 1 / (k + 1)
        through = through + step * (r.through - through)
        boarded = boarded + step * (r.boarded - boarded)
        now, _ = seen(net, net.freq, through, boarded)
        c = np.where(np.isfinite(r.cost), r.cost, 1e6)
        stay = 1 / (1 + np.exp(np.clip(SHARP * (c - limit), -50, 50)))
        q = q + max(step, 0.1) * (wanted * ok * stay - q)
    return q


def morning(
    net,
    decay: float = DECAY,
    wanted: float = WANTED,
    taste: Taste | None = None,
    jobs: np.ndarray | None = None,
) -> np.ndarray:
    """People an hour from every home to every job centre whom today's network carries."""
    taste = taste or Taste()
    empty = assign(net, taste=taste).cost
    share = gravity(net, empty, decay, jobs)
    return carried(net, share * wanted, empty, taste)
