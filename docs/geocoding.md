# Location and map coordinates

## Accuracy tiers

Every stop in [`data/uk_mobile_library_stops_accuracy.csv`](../data/uk_mobile_library_stops_accuracy.csv) and [`data/uk_mobile_library_stops.geojson`](../data/uk_mobile_library_stops.geojson) is graded in [`scripts/combine.py`](../scripts/combine.py):

| Tier | Confidence | Source | Radius (m) | Stops | Share |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `exact` | High | `manual_verified` (5m) or `council_gis` (10m) | 5–10 | 2,993 | 35.4% |
| `landmark` | High | Matched named place (`osm_poi`, `gazetteer_poi`) | 35 | 523 | 6.2% |
| `postcode` | Moderate | Postcode centre (`postcode_centroid`) | 200 | 3,560 | 42.1% |
| `street` | Low | Street midpoint or approximate pin (`osm_street_approx`, `street_approximate`) | 300–400 | 760 | 9.0% |
| `community` | Low | Village/town centre (`settlement_centroid`) | 1,000 | 627 | 7.4% |

* **High confidence (`exact` + `landmark`):** 41.5% (3,516 stops)
* **Moderate confidence (`postcode`):** 42.1% (3,560 stops)
* **Low confidence (`street` + `community`):** 16.4% (1,387 stops)

Coordinates use 5 decimal places (~1.1 m precision) and are checked against council area boxes in [`geocache/authority_bboxes.json`](../geocache/authority_bboxes.json).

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
