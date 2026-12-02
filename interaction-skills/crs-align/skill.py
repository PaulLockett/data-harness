"""crs-align — reproject coordinates onto one geographic frame.

Exercises the `crs_align` substrate primitive (helpers.py): geographic
coordinates in one CRS are reprojected to another, so every Place in the
dataset sits on a single frame before distances and paths between
them are computed. The fixture reprojects WGS84 (EPSG:4326) to Web
Mercator (EPSG:3857) — a projection with exact, citable constants.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve()
if str(_HERE.parent.parent.parent) not in sys.path:
    sys.path.insert(0, str(_HERE.parent.parent.parent))


def run(inputs_dir: Path) -> dict:
    inputs_dir = Path(inputs_dir)
    from helpers import crs_align

    pts = json.loads((inputs_dir / "points.json").read_text())
    src, dst = "EPSG:4326", "EPSG:3857"

    lonlat = [(p["lon"], p["lat"]) for p in pts]
    projected = crs_align(lonlat, src, dst)
    roundtrip = crs_align(projected, dst, src)

    proj_map = {p["id"]: [round(x, 4), round(y, 4)]
                for p, (x, y) in zip(pts, projected)}
    max_err = max(max(abs(p["lon"] - rx), abs(p["lat"] - ry))
                  for p, (rx, ry) in zip(pts, roundtrip))

    order = sorted(range(len(pts)), key=lambda i: pts[i]["lat"])
    ys = [projected[i][1] for i in order]
    mono = all(ys[j] <= ys[j + 1] + 1e-6 for j in range(len(ys) - 1))

    by_id = {p["id"]: i for i, p in enumerate(pts)}
    ox, oy = projected[by_id["origin"]]
    ax, _ay = projected[by_id["antimeridian-eq"]]

    return {
        "n_points": len(pts),
        "src_crs": src,
        "dst_crs": dst,
        "projected": proj_map,
        "origin_x": round(ox, 6),
        "origin_y": round(oy, 6),
        "antimeridian_x": round(ax, 4),
        "max_roundtrip_error_deg": round(max_err, 12),
        "y_increases_with_latitude": mono,
    }
