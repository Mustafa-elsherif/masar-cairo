"""Work out the plan: today's riders, service moved between routes, then new lines one by one.

Takes about 45 minutes on two cores. Writes data/riders.npy and data/plan.npz, which the
evaluation and the page read, and docs/lines.json with what each new line added.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from masar import data, demand, network
from masar.plan import Planner

ROOT = Path(__file__).resolve().parent.parent


def main(lines: int) -> None:
    begin = time.time()

    def say(*words):
        print(f"{time.time() - begin:6.0f} s", *words, flush=True)

    folder = data.fetch(ROOT / "data")
    path = folder / "network.npz"
    if not path.exists():
        network.build(folder).save(path)
    net = network.Network.load(path)
    riders = demand.morning(net)
    np.save(folder / "riders.npy", riders.astype("f4"))
    n = riders.sum()
    say(f"{n:,.0f} riders an hour")
    planner = Planner(net, riders)
    planner.settle(50)
    say(f"service moved: {planner.last.total / n:.2f} weighted minutes a rider")
    moved = planner.level.copy()
    planner.add_lines(
        lines,
        report=lambda h: say(
            f"{h['route']} ({h['kind']}, {h['freq']:.0f} an hour): {h['total'] / n:.2f}"
        ),
    )
    planner.settle(25, count=6)
    plan = planner.plan()
    plan.net.save(folder / "plan_network.npz")
    np.savez_compressed(folder / "plan.npz", level=plan.level, moved=moved, recorded=plan.recorded)
    history = [
        {**h, "total": h["total"] / n, "priced": h["priced"] / n, "saved": h["saved"] / n}
        for h in plan.history
    ]
    (ROOT / "docs" / "lines.json").write_text(json.dumps(history, indent=1) + "\n", "utf-8")
    say(f"done: {planner.last.total / n:.2f}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lines", type=int, default=40)
    main(p.parse_args().lines)
