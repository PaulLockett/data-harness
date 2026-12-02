# crs-align — reproject coordinates onto one geographic frame

## What it does

Reprojects geographic coordinates from one coordinate reference system
to another via pyproj, with `always_xy=True` so (lon, lat) ordering is
forced regardless of a CRS's native axis order — the single most common
CRS bug, designed out.

Use it to put every place on one frame before distances and paths
are computed: a port given in WGS84 lat/lon and a
county given in a state-plane CRS cannot be measured against each other
until they share a frame.

## Inputs

- `inputs/points.json` — a JSON array of `{id, lon, lat}` objects in
  WGS84 (EPSG:4326).

## Output

`n_points`, `src_crs`, `dst_crs`, the `projected` coordinate map, the
`origin`/`antimeridian` projected anchors, `max_roundtrip_error_deg`,
and `y_increases_with_latitude`.

## Predicates

WGS84 → Web Mercator has exact constants: the origin maps to (0, 0) and
the antimeridian-at-equator maps to x = 20037508.34 m. A reprojection
composed with its inverse is the identity, so the round-trip error is
~0. Web Mercator's y is strictly increasing in latitude.

## External anchor

The EPSG:3857 (Web Mercator) projection — origin at (0, 0), world extent
±20037508.34 m (epsg.io/3857). pyproj / PROJ transformation accuracy.
