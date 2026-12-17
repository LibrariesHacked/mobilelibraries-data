# Location and map coordinates

## Accuracy tiers

Every stop in [`data/uk_mobile_library_stops_accuracy.csv`](../data/uk_mobile_library_stops_accuracy.csv) and [`data/uk_mobile_library_stops.geojson`](../data/uk_mobile_library_stops.geojson) is graded in [`scripts/combine.py`](../scripts/combine.py):

| Tier | Confidence | Source | Radius (m) | Stops | Share |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `exact` | High | `manual_verified` (5m) or `council_gis` (10m, only where the stop's coordinates are found in the council's archived map data) | 5–10 | 2,874 | 33.8% |
| `landmark` | High | Matched named place (`osm_poi`, `gazetteer_poi`) | 35 | 591 | 7.0% |
| `postcode` | Moderate | Published postcode centre (`postcode_centroid`; Voronoi half-neighbour radius) | 25–1,500 (median 62) | 3,219 | 37.9% |
| `street` | Low | Street midpoint or approximate pin (`osm_street_approx`, `street_approximate`) | 300–400 | 911 | 10.7% |
| `community` | Low | Village/town centre (`settlement_centroid`, 1,000+ m), a postcode centre that does not match the stop's coordinates, or a point shared by 5+ different stops (`shared_fallback_point`, 2,000–10,000 m) | 1,000–10,000+ | 855 | 10.1% |
| `unlocated` | None | Home visits and stops with no published location (no coordinates) | n/a | 49 | 0.6% |

* **High confidence (`exact` + `landmark`):** 40.8% (3,469 stops)
* **Moderate confidence (`postcode`):** 37.9% (3,219 stops)
* **Low confidence (`street` + `community`):** 20.8% (1,766 stops)

### By nation

| Nation | Stops | High confidence | Moderate (Postcode) | Low confidence |
| :--- | :--- | :--- | :--- | :--- |
| England | 6,473 | **46.5%** (2,607 exact, 406 landmark) | 32.6% (2,108) | 20.2% (689 street, 621 community); 42 not located |
| Scotland | 1,493 | **27.5%** (243 exact, 167 landmark) | 46.1% (688) | 26.0% (187 street, 201 community); 7 not located |
| Wales | 250 | **8.8%** (1 exact, 21 landmark) | 72.0% (180) | 19.2% (31 street, 17 community) |
| Northern Ireland | 287 | **8.4%** (23 exact, 1 landmark) | 84.7% (243) | 7.0% (4 street, 16 community) |

Coordinates use 5 decimal places (~1.1 m precision) and are checked against council area boxes in [`geocache/authority_bboxes.json`](../geocache/authority_bboxes.json).

### How tiers are evidenced

Tiers are assigned per stop by [`scripts/combine.py`](../scripts/combine.py), not per council:

* **`exact` / `council_gis`:** the stop's coordinates must appear in the council's archived map data under `raw/`. [`scripts/verify_gis_provenance.py`](../scripts/verify_gis_provenance.py) does this match and writes [`geocache/gis_verified_stops.json`](../geocache/gis_verified_stops.json). Stops from a "GIS council" that do not match fall through to the normal order below (for example York's coordinates come from postcodes, so they are graded `postcode`).
* **`shared_fallback_point`:** five or more different stops in one council with identical coordinates cannot all be precise, so they are graded `community` (2,000 m if they are in one settlement, 10,000 m if they span several places). This catches Kirkwall's postcode being used for outer-island stops.
* **Postcode centre check:** a stop is only `postcode` if its coordinate is within 2 km of the centroid of its published postcode ([`geocache/postcode_centroids.json`](../geocache/postcode_centroids.json), refreshed by [`scripts/cache_postcode_centroids.py`](../scripts/cache_postcode_centroids.py)). Otherwise it is graded `community` with a radius at least as large as the mismatch.
* **`unlocated`:** home visits and stops with no published location have blank coordinates and postcode.
* Stops more than 5 km from their postcode centroid are also listed in `data/uk_mobile_library_plausibility.csv` as `postcode_coordinate_mismatch` for manual review.

LibrariesNI's `Cross Border Mobile` also serves 8 stops in Co. Donegal (Republic of Ireland), so a few stops fall outside the UK.

## Lookup order

```mermaid
flowchart TD
    S["Stop text & council"] --> A["1. Manual pins (geocache/manual_pins.json)"]
    A -->|miss| B["2. Saved stops (geocache/stops_reference.json)"]
    B -->|miss| C["3. Full UK postcode (Postcodes.io)"]
    C -->|miss| D["4. Street or landmark (OpenStreetMap Nominatim)"]
    D -->|miss| E["5. Village or town centre (Postcodes.io)"]
```

* [`geocache/stops_reference.json`](../geocache/stops_reference.json) matches the full key (`council::community::stop`) so generic names like `Church` or `Square` do not mix up villages.

## Fixing stop locations

```bash
# Auto-upgrade stops using OpenStreetMap streets and landmarks
python scripts/upgrade_coordinates.py --authority leicestershire --limit 50

# Export stops for manual Street View review, then import fixes
python scripts/manual_geocode.py --export-queue
python scripts/manual_geocode.py --import-queue data/geocoding_review_queue.csv
python scripts/manual_geocode.py --update --authority conwy --community "Capel Curig" --stop "Caffi Siabod" --lat 53.10264 --lon -3.90615 --notes "Checked on Street View"
```
