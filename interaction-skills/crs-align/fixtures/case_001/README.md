# case_001 — WGS84 → Web Mercator, five points

Contract-tests `crs-align`: five points in WGS84 (EPSG:4326) reprojected
to Web Mercator (EPSG:3857), the projection whose constants are exact
and citable.

## The fixture

`inputs/points.json` holds five points: two analytic anchors — the
projection origin (0°, 0°) and the antimeridian-on-the-equator
(180°, 0°) — and three real port cities of the US domestic slave
trade: New Orleans, Charleston, and Richmond.

## Predicate anchors — external citations

| Predicate | Asserted | Anchor |
|---|---|---|
| `origin_x`, `origin_y` ≈ 0 | (0°, 0°) → (0, 0) m | the Web Mercator projection origin (epsg.io/3857) |
| `antimeridian_x` ≈ 20037508.34 | (180°, 0°) → x = 20037508.34 m | the Web Mercator world extent — R·π, R = 6378137 m (epsg.io/3857) |
| `max_roundtrip_error_deg` ≈ 0 | 4326→3857→4326 returns the input | a transform composed with its inverse is the identity |
| `y_increases_with_latitude` = true | projected y is monotone in latitude | Web Mercator y(φ) = R·ln(tan(π/4 + φ/2)) is strictly increasing |

The three ports' projected y-coordinates rise with their latitudes —
New Orleans (29.95°N) < Charleston (32.78°N) < Richmond (37.54°N).

## Spoof matrix

- Dropping `always_xy=True` → lat/lon axis swap; the origin stays (0, 0)
  but the ports' x and y transpose and `y_increases_with_latitude` fails.
- Wrong target CRS → `antimeridian_x` leaves the Web Mercator extent.
- A one-way transform with no true inverse → the round-trip error
  explodes.

## Citation

EPSG:3857 Web Mercator — https://epsg.io/3857 — origin (0, 0), world
extent ±20037508.34 m. PROJ / pyproj `Transformer`.
