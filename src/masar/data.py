"""The source files: pinned to one commit, checked by hash, kept outside the repository.

All were prepared by Transport for Cairo: the surveyed network of buses, minibuses and
microbuses, the metro's three lines, the 2017 census by shiyakha (the smallest census area),
and estimated jobs. Nothing here is invented.
"""

from __future__ import annotations

import hashlib
import urllib.request
from pathlib import Path

COMMIT = "ac9cc4315465e160a796c6189839c4e3e8d5184a"
BASE = f"https://raw.githubusercontent.com/transportforcairo/wri-numo_access-analysis/{COMMIT}/"
FILES = {  # name here: (path there, SHA-256)
    "roads.zip": (
        "data_raw/Cairo/GTFS/gcr_feed_lava_5.zip",
        "2f396a546bb4d220337ee1c2a05e7a6e0dab72d9bcd928bd15e5c59a8b86982f",
    ),
    "metro.zip": (
        "data_raw/Cairo/GTFS/nat_metro_3_lines.zip",
        "fc3ef8c4fb67555658338b345d9334384aefa0fbe088ed877bfeca86b02de8c9",
    ),
    "homes.geojson": (
        "data_raw/Cairo/level_i/census_hex_fixed.geojson",
        "7c1b0f3653df04172eb38bce898ab881aec0597299bfbf60358adfd56ab6a751",
    ),
    "census.geojson": (
        "data/Cairo/level_i_ii/census_blocks.geojson",
        "447a856c475624121b9125d6c6876949e6331daf525a2aad6dc05508c95c9ba1",
    ),
    "shiyakhas.geojson": (
        "data_raw/Cairo/level_i/gcr_shiyakhas_with_jobs.geojson",
        "75a4663ca129095ac7c97aa4f777cddbb3a9e5eb071b458ed9ba0f7269c105c2",
    ),
    "published_access.geojson": (
        "data/Cairo/level_i_ii/accessibility_results.geojson",
        "9cb837d011e346ddedd5392e1a3afa047a373c9b2cfa158bcd7c3cd331d83e12",
    ),
}
LIMIT = 40_000_000


def fetch(folder: Path, names=None) -> Path:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name in names or FILES:
        there, total = FILES[name]
        path = folder / name
        if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == total:
            continue
        with urllib.request.urlopen(BASE + there, timeout=300) as reply:  # noqa: S310 - fixed https
            raw = reply.read(LIMIT + 1)
        if len(raw) > LIMIT or hashlib.sha256(raw).hexdigest() != total:
            raise ValueError(f"{name} is not the expected file; refusing to use it")
        path.write_bytes(raw)
    return folder
