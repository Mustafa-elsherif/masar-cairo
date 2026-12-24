"""Draw the page's map: the city as asphalt, its people as the grain, services as road paint.

Writes docs/map/*.webp and docs/map/places.json. The people are Meta's 30 m population map
(CC BY 4.0), the water is from OpenStreetMap through Overture Maps (ODbL), and the services
are the surveyed ones and the plan's, added up street by street. Needs data/plan.npz and the
extra "map" packages.
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
import pyarrow.dataset as ds
import pyarrow.fs as fs
import pyarrow.parquet as pq
import rasterio
import shapely
from rasterio.windows import from_bounds

from masar.geometry import shapes
from masar.network import KM, Network

ROOT = Path(__file__).resolve().parent.parent
DATA, OUT = ROOT / "data", ROOT / "docs" / "map"
BOX = (30.86, 29.735, 31.77, 30.305)  # west, south, east, north
LOW, HIGH = np.array(BOX[:2]) * KM, np.array(BOX[2:]) * KM
WIDE = 2600
SCALE = WIDE / (HIGH - LOW)[0]  # pixels a kilometre
TALL = round((HIGH - LOW)[1] * SCALE)
FINE = 2  # services are added up on a grid this much finer
RELEASE = "overturemaps-us-west-2/release/2026-12-16.0"
PEOPLE = (
    "https://dataforgood-fb-data.s3.amazonaws.com/hrsl-cogs/hrsl_general/v1.5/"
    "cog_globallat_{}_lon_30_general-v1.5.{}.tif"
)
TILES = ((30, 3, 30.0, 90.0), (20, 5, -90.0, 30.0))  # name, version, and latitudes to take
STEPS = ((3, 0), (25, 1), (70, 2), (150, 3), (300, 4.5))  # vehicles an hour, brush radius
WHITE, YELLOW, RED = (240, 236, 224), (255, 204, 51), (222, 84, 66)
BLUE, ASPHALT = (32, 74, 140), (47, 48, 50)
PLACES = [  # name in Overture's divisions, name shown, Arabic name, shown only when close
    ("Cairo", "Tahrir", "التحرير", False),
    ("6th of October", "6th of October", "٦ أكتوبر", False),
    ("Giza", "Giza", "الجيزة", False),
    ("Nasr City", "Nasr City", "مدينة نصر", False),
    ("Helwan", "Helwan", "حلوان", False),
    ("Shubra al Khayma", "Shubra El Kheima", "شبرا الخيمة", False),
    ("New Cairo", "New Cairo", "القاهرة الجديدة", False),
    ("Al-Obour", "El Obour", "العبور", False),
    ("Badr", "Badr", "بدر", False),
    ("Heliopolis", "Heliopolis", "مصر الجديدة", False),
    ("10th of Ramadan City", "10th of Ramadan", "العاشر من رمضان", False),
    ("Imbaba", "Imbaba", "إمبابة", True),
    ("Zamalek", "Zamalek", "الزمالك", True),
    ("Abbasseya", "Abbaseya", "العباسية", True),
    ("Ain Shams", "Ain Shams", "عين شمس", True),
    ("Bulaq Al-Dakrour", "Bulaq El Dakrour", "بولاق الدكرور", True),
    ("Ash Sheikh Zayed", "Sheikh Zayed", "الشيخ زايد", True),
    ("El Shorouk", "El Shorouk", "الشروق", True),
    ("Al-Hawamidyah", "El Hawamdeya", "الحوامدية", True),
    ("Qalyub", "Qalyub", "قليوب", True),
    ("Fifteenth Of May", "15th of May", "١٥ مايو", True),
    ("Masr Al-Qadima", "Old Cairo", "مصر القديمة", True),
    ("El Mohandesin", "Mohandessin", "المهندسين", True),
    ("Madinaty", "Madinaty", "مدينتي", True),
    ("Al Qanatir al Khairiya", "El Qanater", "القناطر الخيرية", True),
    ("Al-Zaitoun", "El Zeitoun", "الزيتون", True),
    ("Wadi Hof", "Wadi Hof", "وادي حوف", True),
]


def pixels(km: np.ndarray, scale: float = 1) -> np.ndarray:
    return np.column_stack([km[:, 0] - LOW[0], HIGH[1] - km[:, 1]]) * SCALE * scale


def overture(theme: str, kind: str, columns: list[str]) -> list[dict]:
    path = DATA / f"overture_{kind}.parquet"
    if not path.exists():
        s3 = fs.S3FileSystem(anonymous=True, region="us-west-2")
        there = ds.dataset(f"{RELEASE}/theme={theme}/type={kind}/", filesystem=s3)
        b = [ds.field("bbox", k) for k in ("xmin", "ymin", "xmax", "ymax")]
        here = (b[0] < BOX[2]) & (b[2] > BOX[0]) & (b[1] < BOX[3]) & (b[3] > BOX[1])
        pq.write_table(there.to_table(columns=columns, filter=here), path)
    return pq.read_table(path).to_pylist()


def people() -> np.ndarray:
    """People in each pixel. Each 30 m cell is nudged at random, so that two grids of nearly
    the same size do not beat against each other."""
    rng, total = np.random.default_rng(1), np.zeros(WIDE * TALL)
    for tile, version, south, north in TILES:
        path = DATA / f"people_{tile}.npz"
        if not path.exists():
            with rasterio.open(PEOPLE.format(tile, version)) as r:
                low, high = max(BOX[1], r.bounds.bottom), min(BOX[3], r.bounds.top)
                w = from_bounds(BOX[0], low, BOX[2], high, r.transform)
                w = w.round_offsets().round_lengths()
                a, t = np.nan_to_num(r.read(1, window=w)), r.window_transform(w)
            np.savez_compressed(path, a=a.astype("f4"), t=np.array(t)[:6])
        with np.load(path) as f:
            a, t = f["a"], f["t"]
        row, col = np.nonzero(a > 0)
        lon, lat = t[2] + (col + 0.5) * t[0], t[5] + (row + 0.5) * t[4]
        keep = (lat >= south) & (lat < north)
        at = pixels(np.column_stack([lon, lat])[keep] * KM)
        at = np.floor(at + rng.uniform(-0.5, 0.5, at.shape)).astype(int)
        ok = (at >= 0).all(1) & (at[:, 0] < WIDE) & (at[:, 1] < TALL)
        total += np.bincount(at[ok, 1] * WIDE + at[ok, 0], a[row, col][keep][ok], len(total))
    return total.reshape(TALL, WIDE)


def water() -> np.ndarray:
    """How much of each pixel is water, from 0 to 1."""
    out = np.zeros((TALL, WIDE), np.uint8)

    def ring(r):
        return np.round(pixels(np.array(r.coords)[:, :2] * KM) * 16).astype(np.int32)

    thin = {"canal": 150, "river": 255, "drain": 70}
    for w in overture("base", "water", ["geometry", "subtype", "class"]):
        for part in shapely.get_parts(shapely.from_wkb(w["geometry"])):
            if part.geom_type == "Polygon":
                if w["subtype"] in ("river", "lake", "canal", "water", "reservoir"):
                    rings = [ring(r) for r in (part.exterior, *part.interiors)]
                    cv2.fillPoly(out, rings, 255, cv2.LINE_AA, 4)
            elif w["class"] in thin and part.geom_type == "LineString":
                line = np.zeros_like(out)
                cv2.polylines(line, [ring(part)], False, thin[w["class"]], 1, cv2.LINE_AA, 4)
                np.maximum(out, line, out=out)
    return out / 255


def flow(ways: list[np.ndarray], freq: np.ndarray) -> np.ndarray:
    """Vehicles an hour through each small square, all lines added up."""
    wide, tall = WIDE * FINE, TALL * FINE
    out = np.zeros(wide * tall)
    for way, f in zip(ways, freq, strict=True):
        xy = pixels(way, FINE)
        far = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]
        s = np.arange(0, far[-1], 0.5)
        x, y = (np.floor(np.interp(s, far, v)).astype(int) for v in xy.T)
        ok = (x >= 0) & (x < wide) & (y >= 0) & (y < tall)
        out[np.unique(y[ok] * wide + x[ok])] += f
    return out.reshape(tall, wide)


def strokes(flow: np.ndarray) -> np.ndarray:
    """Paint: the busier the street, the wider and brighter the brush. From 0 to 1."""
    out = np.zeros(flow.shape, np.float32)
    for least, radius in STEPS:
        mask = (flow >= least).astype(np.uint8)
        if radius:
            brush = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(2 * radius + 1),) * 2)
            mask = cv2.dilate(mask, brush)
        out = np.maximum(out, mask * (0.42 + 0.58 * min(1, (least / 200) ** 0.5)))
    return cv2.resize(out, (WIDE, TALL), interpolation=cv2.INTER_AREA)


def save(name: str, colour, alpha: np.ndarray, quality: int = 82) -> None:
    """A layer of one colour, or of several: alpha decides where each shows."""
    image = np.zeros((TALL, WIDE, 4), np.uint8)
    image[..., :3] = np.asarray(colour, np.uint8)[..., ::-1]
    image[..., 3] = np.round(alpha * 255)
    path = OUT / f"{name}.webp"
    cv2.imwrite(str(path), image, [cv2.IMWRITE_WEBP_QUALITY, quality])
    print(f"{path.name}: {path.stat().st_size / 1000:.0f} kB", flush=True)


def ground() -> None:
    rng = np.random.default_rng(2)
    grain = rng.normal(0, 1, (TALL, WIDE)).astype(np.float32)
    here = np.clip(np.sqrt(people() / 90), 0, 1.25)
    tone = 1.3 * grain + here * (50 + 15 * grain)
    image = np.array(ASPHALT) + tone[..., None]
    wet = water()[..., None]
    image = image * (1 - wet) + np.array(BLUE) * wet
    save("ground", np.clip(image, 0, 255), np.ones((TALL, WIDE)), 62)


def places() -> list[dict]:
    known: dict[str, shapely.Point] = {}
    for r in overture("divisions", "division", ["geometry", "names", "subtype", "class"]):
        name = dict((r["names"] or {}).get("common") or []).get("en")
        if name and r["subtype"] in ("locality", "macrohood"):
            known.setdefault(name, shapely.from_wkb(r["geometry"]))
    out = []
    for name, english, arabic, close in PLACES:
        x, y = pixels(np.array([[known[name].x, known[name].y]]) * KM)[0].round().astype(int)
        out.append({"en": english, "ar": arabic, "x": int(x), "y": int(y), "close": close})
    return out


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    ground()
    net = Network.load(DATA / "network.npz")
    ways = shapes(net, DATA)
    with np.load(DATA / "plan.npz") as f:
        level = f["level"][: len(net.route_id)][net.line_route]
    now, then = flow(ways, net.freq), flow(ways, net.freq * level)
    save("today", WHITE, strokes(now))
    save("plan", WHITE, strokes(then))
    more, less = strokes(np.maximum(then - now, 0)), strokes(np.maximum(now - then, 0))
    colour = np.where((more >= less)[..., None], YELLOW, RED)
    save("change", colour, np.maximum(more, less))
    text = json.dumps(places(), ensure_ascii=False, indent=1) + "\n"
    (OUT / "places.json").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
