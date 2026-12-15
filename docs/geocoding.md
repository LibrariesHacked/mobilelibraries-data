# Location and map coordinates

## Accuracy tiers

Every stop in [`data/uk_mobile_library_stops_accuracy.csv`](../data/uk_mobile_library_stops_accuracy.csv) and [`data/uk_mobile_library_stops.geojson`](../data/uk_mobile_library_stops.geojson) is graded in [`scripts/combine.py`](../scripts/combine.py):

| Tier | Confidence | Source | Radius (m) | Stops | Share |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `exact` | High | `manual_verified` (5m) or `council_gis` (10m) | 5–10 | 2,993 | 35.4% |
| `landmark` | High | Matched named place (`osm_poi`, `gazetteer_poi`) | 35 | 591 | 7.0% |
| `postcode` | Moderate | Published postcode centre (`postcode_centroid`; Voronoi half-neighbour radius) | 25–1,500 (median 60) | 3,426 | 40.5% |
| `street` | Low | Street midpoint or approximate pin (`osm_street_approx`, `street_approximate`) | 300–400 | 846 | 10.0% |
| `community` | Low | Village/town centre (`settlement_centroid`) | 1,000 | 607 | 7.2% |

* **High confidence (`exact` + `landmark`):** 42.3% (3,584 stops)
* **Moderate confidence (`postcode`):** 40.5% (3,426 stops)
* **Low confidence (`street` + `community`):** 17.2% (1,453 stops)

### By nation

| Nation | Stops | High confidence | Moderate (Postcode) | Low confidence |
| :--- | :--- | :--- | :--- | :--- |
| England | 6,432 | **48.4%** (2,724 exact, 388 landmark) | 33.0% (2,122) | 18.6% (623 street, 575 community) |
| Scotland | 1,494 | **28.5%** (245 exact, 181 landmark) | 56.8% (849) | 14.7% (188 street, 31 community) |
| Wales | 250 | **8.8%** (1 exact, 21 landmark) | 78.8% (197) | 12.4% (31 street, 0 community) |
| Northern Ireland | 287 | **8.4%** (23 exact, 1 landmark) | 89.9% (258) | 1.7% (4 street, 1 community) |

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
