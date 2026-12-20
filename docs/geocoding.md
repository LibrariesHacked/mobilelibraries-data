---
---

# Location and map coordinates

## Source requirement and current status

Each published coordinate must have one clearly recorded source for that
stop: a matched council location, a documented open-data lookup, or an
explicitly reviewed manual override. Approximate locations must say what they
represent and must not be described as exact stopping points. Keep the stop
when no defensible coordinate is available, but leave its coordinates blank.

**Not every location has a documented source.** Some accuracy labels are
estimates rather than evidence of where a location came from. When maintaining
the data, find a source for those locations or remove the coordinates while
keeping the stop. Rebuild affected routes and national files afterwards.

The accuracy companion file has separate `coordinate_source` and
`coordinate_source_reference` fields for the recorded method and its
reference. `source_review_pending` means the location's source still needs
checking. `unlocated` means the stop has no coordinates. The
[briefing](briefing.md#coordinate-sources) counts these methods separately.
The accuracy tier and radius are distinct estimates: they should reflect the
chosen source and its precision, such as a postcode's spatial extent.

## Accuracy tiers

Every stop in [`data/uk_mobile_library_stops_accuracy.csv`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/data/uk_mobile_library_stops_accuracy.csv) and [`data/uk_mobile_library_stops.geojson`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/data/uk_mobile_library_stops.geojson) is graded in [`scripts/combine.py`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/scripts/combine.py):

These labels and distances are **estimates, not guarantees**. Even the `exact`
label does not prove exactly where the vehicle stops. See the
[data limitations](accuracy-audit-checkpoint.md) and [current summary](briefing.md).

| Tier | Typical source | Estimated radius |
| :--- | :--- | :--- |
| `exact` | A reviewed precise override or a council map coordinate. | 5–10 m |
| `landmark` | A matched named place. | 35 m |
| `postcode` | A postcode centre. | 25–1,500 m |
| `street` | An approximate street location. | 300–400 m |
| `community` | An approximate area or settlement, shared fallback, or conflicting location. | 1,000 m or more |
| `unlocated` | No coordinates available. | — |

Coordinates use 5 decimal places; numeric precision does not imply location accuracy.
Postcode radii are estimated by [`scripts/compute_postcode_radii.py`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/scripts/compute_postcode_radii.py).

### How tiers are evidenced

Tiers are assigned per stop by [`scripts/combine.py`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/scripts/combine.py), not per council:

* **`exact` / `council_gis`:** a council coordinate has a recorded source reference. Some points are matched by stop name and time, while others are matched by coordinate; a coordinate match alone does not establish that it belongs to the right stop.
* **Reviewed override:** A person records a stop-specific override with their name, source, evidence, accuracy tier and estimated radius. Review does not automatically make a location exact. An override takes precedence over council data until it is changed or removed.
* **`osm_area` / `osm_settlement`:** an OpenStreetMap area, settlement or nearby mapped feature gives an approximate location when the stop itself cannot be identified. The reference notes explain what was used. Some areas are several kilometres across.
* **`community_reference`:** a documented non-OSM community location is used as an estimate when the stop itself cannot be identified.
* **`council_map_estimate`:** a council map has a likely point, but differences in the timetable or place name mean the match needs checking. The distance shown reflects the uncertainty.
* **`shared_fallback_point`:** five or more different stops in one council with identical coordinates cannot all be precise, so they are graded `community` (2,000 m if they are in one settlement, 10,000 m if they span several places). A point more than 2 km from its postcode centre is also graded `community`.
* **Postcode centre:** a recorded postcode lookup supports a postcode-based accuracy estimate. A nearby postcode alone does not establish coordinate provenance.
* **`unlocated`:** stops without coordinates, including locations still to be checked.
* **`unverified_coordinates`:** a cached coordinate disagrees with the coordinate in the data. This does not identify which coordinate has a valid source. The published location needs a documented source, or its coordinates must be cleared while retaining the stop.
* Stops more than 5 km from their postcode centroid are also listed in `data/uk_mobile_library_plausibility.csv` as `postcode_coordinate_mismatch` for manual review.

## Lookup order

```mermaid
flowchart TD
    S["Stop text & council"] --> A["1. Reviewed stop-specific overrides"]
    A -->|miss| B["2. Matched council location"]
    B -->|miss| C["3. Documented open-data lookups"]
    C -->|no improvement| D["4. Documented cached location"]
    D -->|no location| E["5. Keep stop without coordinates"]
```

* [`geocache/stops_reference.json`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/geocache/stops_reference.json) matches the full key (`council::community::stop`) so generic names like `Church` or `Square` do not mix up villages.
* The shared geocoder reuses sourced postcode results, batches missing postcodes, and retains a documented cached location if a better lookup is unavailable. On later runs it checks whether a postcode-based location can be improved using OpenStreetMap; these requests are rate-limited. Conflicting council points for the same stop identity stop the refresh for review. Some authority scripts still need to adopt this workflow before a full refresh.

## Fixing stop locations

```bash
# Export stops for review, then import explicitly verified fixes
python scripts/manual_geocode.py --export-queue
python scripts/manual_geocode.py --import-queue data/geocoding_review_queue.csv
python scripts/manual_geocode.py --update --authority "Conwy" --community "Capel Curig" --stop "Caffi Siabod" --lat 53.10264 --lon -3.90615 --reviewed-by "Reviewer" --source-reference "https://example.org/map" --accuracy landmark --estimated-radius-m 35 --notes "Checked against council stop map"
```

Use sources you have permission to reuse. For spreadsheet imports, fill in both
coordinates, `verified=yes`, `reviewed_by`, `source_reference`, `new_accuracy_tier`,
`new_estimated_radius_m` and `verification_notes`. Set the tier and radius from
the evidence, not from the fact that the override was reviewed. After a
scraper refresh, run `python scripts/manual_geocode.py --apply-overrides`, then
rebuild affected routes and national files. The build stops if an override
has not been applied to an authority file. If applying an override fails after
it is saved, fix the reported problem and run `--apply-overrides` again.

The review queue puts locations with plausibility flags or an omitted
travel-time problem first, followed by less precise locations. Within each
priority it puts larger estimated distances first. An omitted-route note
appears against every stop in that route: it does not mean each stop is wrong.
