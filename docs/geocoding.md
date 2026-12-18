# Location and map coordinates

## Accuracy tiers

Every stop in [`data/uk_mobile_library_stops_accuracy.csv`](../data/uk_mobile_library_stops_accuracy.csv) and [`data/uk_mobile_library_stops.geojson`](../data/uk_mobile_library_stops.geojson) is graded in [`scripts/combine.py`](../scripts/combine.py):

These labels and distances are **estimates, not guarantees**. Even the `exact`
label does not prove exactly where the vehicle stops. See the
[audit checkpoint](accuracy-audit-checkpoint.md) and [current summary](briefing.md).

| Tier | Typical source |
| :--- | :--- |
| `exact` | A reviewed override or a coordinate found in archived council map data. |
| `landmark` | A matched named place. |
| `postcode` | A postcode centre. |
| `street` | An approximate street location. |
| `community` | An approximate area or settlement, shared fallback, or conflicting location. |
| `unlocated` | No coordinates available. |

Coordinates use 5 decimal places; numeric precision does not imply location accuracy.

### How tiers are evidenced

Tiers are assigned per stop by [`scripts/combine.py`](../scripts/combine.py), not per council:

* **`exact` / `council_gis`:** the stop's coordinates appear in an archived council map. Some points are matched by stop name and visit time; others are matched by coordinate using [`scripts/verify_gis_provenance.py`](../scripts/verify_gis_provenance.py). A coordinate match alone does not prove that the point is the right stop.
* **Reviewed override:** A person can record a stop-specific override with their name and the evidence they checked. An override takes precedence over council data until it is changed or removed. Old manual pins were cleared; they are not treated as verified overrides.
* **`osm_area` / `osm_settlement`:** an OpenStreetMap area, settlement or nearby mapped feature gives an approximate location when the stop itself cannot be identified. The reference notes explain what was used. Some areas are several kilometres across.
* **`community_reference`:** a documented non-OSM community location is used as an estimate when the stop itself cannot be identified.
* **`council_map_estimate`:** a council map has a likely point, but differences in the timetable or place name mean the match needs checking. The distance shown reflects the uncertainty.
* **`shared_fallback_point`:** five or more different stops in one council with identical coordinates cannot all be precise, so they are graded `community` (2,000 m if they are in one settlement, 10,000 m if they span several places). This catches Kirkwall's postcode being used for outer-island stops.
* **Postcode centre check:** a stop is only `postcode` if its coordinate is within 2 km of the centroid of its published postcode ([`geocache/postcode_centroids.json`](../geocache/postcode_centroids.json), refreshed by [`scripts/cache_postcode_centroids.py`](../scripts/cache_postcode_centroids.py)). Otherwise it is graded `community` with a radius at least as large as the mismatch.
* **`unlocated`:** stops without coordinates, including locations still to be checked.
* **`unverified_coordinates`:** the available location evidence disagrees with the coordinate in the data. The distance shown accounts for the disagreement but is not a guaranteed error bound.
* Stops more than 5 km from their postcode centroid are also listed in `data/uk_mobile_library_plausibility.csv` as `postcode_coordinate_mismatch` for manual review.

LibrariesNI's `Cross Border Mobile` also serves 8 stops in Co. Donegal (Republic of Ireland), so a few stops fall outside the UK.

## Lookup order

```mermaid
flowchart TD
    S["Stop text & council"] --> A["1. Reviewed stop-specific overrides"]
    A -->|miss| B["2. Matched council location"]
    B -->|miss| C["3. Saved open-data references"]
    C -->|miss| D["4. Postcode, street or named place"]
    D -->|miss| E["5. Village or town centre"]
```

* [`geocache/stops_reference.json`](../geocache/stops_reference.json) matches the full key (`council::community::stop`) so generic names like `Church` or `Square` do not mix up villages.

## Fixing stop locations

```bash
# Export stops for review, then import explicitly verified fixes
python scripts/manual_geocode.py --export-queue
python scripts/manual_geocode.py --import-queue data/geocoding_review_queue.csv
python scripts/manual_geocode.py --update --authority "Conwy" --community "Capel Curig" --stop "Caffi Siabod" --lat 53.10264 --lon -3.90615 --reviewed-by "Reviewer" --notes "Checked against council stop map"
```

Use sources you have permission to reuse. For spreadsheet imports, fill in both
coordinates, `verified=yes`, `reviewed_by` and `verification_notes`. After a
scraper refresh, run `python scripts/manual_geocode.py --apply-overrides`, then
rebuild affected routes and national files. The build stops if an override
has not been applied to an authority file. If applying an override fails after
it is saved, fix the reported problem and run `--apply-overrides` again.

The review queue puts locations with plausibility flags or an omitted
travel-time problem first, followed by less precise locations. Within each
priority it puts larger estimated distances first. An omitted-route note
appears against every stop in that route: it does not mean each stop is wrong.
There were no reviewed overrides in use on 18 December 2026.
