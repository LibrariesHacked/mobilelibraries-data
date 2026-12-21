---
layout: page
---

# Location and map coordinates

## Source requirement and current status

The project aims to record a source for each stop's coordinates: a matched council location, a documented open-data lookup, or a reviewed manual override. Approximate locations represent the place or area described by their source, rather than an exact stopping position. Stops without a defensible location remain in the data with blank coordinates.

The accuracy companion file has separate `coordinate_source` and `coordinate_source_reference` fields for the recorded method and its reference. `source_review_pending` means the location's source still needs checking. `unlocated` means the stop has no coordinates. The [briefing](briefing.md#coordinate-sources) counts these methods separately. The accuracy tier and radius are distinct estimates intended to reflect the chosen source and its precision, such as a postcode's spatial extent.

## Accuracy tiers

[`scripts/combine.py`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/scripts/combine.py) grades each stop in the [accuracy file](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/data/uk_mobile_library_stops_accuracy.csv). The [GeoJSON](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/data/uk_mobile_library_stops.geojson) includes only located stops. Grades and distances are **estimates, not guarantees**: even `exact` does not prove where the vehicle stops. See the [briefing](briefing.md#location-accuracy) for counts.

| Tier        | Typical source                                                               | Estimated radius |
| :---------- | :--------------------------------------------------------------------------- | :--------------- |
| `exact`     | A reviewed precise override or a council map coordinate.                     | 5–10 m           |
| `landmark`  | A matched named place.                                                       | 35 m by default; reviewed estimates may vary |
| `postcode`  | A postcode centre.                                                           | 25–1,500 m       |
| `street`    | An approximate street location.                                              | 300–400 m by default; reviewed estimates may vary |
| `community` | An approximate area or settlement, shared fallback, or conflicting location. | 1,000 m or more  |
| `unlocated` | No coordinates available.                                                    | —                |

Coordinates use 5 decimal places but this does not mean data is precise to that level. Postcode radii are estimated by [`scripts/compute_postcode_radii.py`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/scripts/compute_postcode_radii.py).

### How tiers are evidenced

Tiers are assigned per stop, not per council:

- **Council coordinates (`exact` / `council_gis`):** A council coordinate has a recorded source reference. Some points are matched by stop name and time, while others are matched by coordinate; a coordinate match alone does not establish that it belongs to the right stop.
- **Reviewed stop corrections (`manual_override`):** A reviewer records the stop, source, evidence, accuracy tier and estimated radius. Review does not automatically make a location exact. A reviewed correction takes precedence over council data until it is changed or removed.
- **OpenStreetMap estimates (`osm_area` / `osm_settlement`):** An area, settlement or nearby mapped feature gives an approximate location when the stop itself cannot be identified. The reference notes explain what was used. Some areas are several kilometres across.
- **Community location estimates (`community_reference`):** A documented non-OpenStreetMap location is used as an estimate when the stop itself cannot be identified.
- **Estimated council map matches (`council_map_estimate`):** A council map has a likely point, but differences in the timetable or place name mean the match needs checking. The distance shown reflects the uncertainty.
- **Shared fallback locations (`shared_fallback_point`):** Five or more different stops in one council with identical coordinates cannot all be precise, so they are graded `community` (2,000 m if they are in one settlement, 10,000 m if they span several places). A point more than 2 km from its postcode centre is also graded `community`.
- **Postcode-based locations (`postcode_api`):** A recorded postcode lookup supports a postcode-based accuracy estimate. A nearby postcode alone does not establish where the coordinate came from.
- **Stops without coordinates (`unlocated`):** These stops have no coordinates, including locations still to be checked.
- **Conflicting cached coordinates (`unverified_coordinates`):** A cached coordinate disagrees with the coordinate in the data. This does not identify which coordinate has a valid source. The location remains subject to source review; without a documented source, the stop is retained without coordinates.
- **Postcode distance checks:** Stops more than 5 km from their postcode centroid are flagged for [manual review](assurance.md#checking-timetables-and-routes).

## Lookup order

```mermaid
flowchart TD
    S["Stop text & council"] --> A["1. Reviewed stop-specific overrides"]
    A -->|miss| B["2. Matched council location"]
    B -->|miss| C["3. Documented open-data lookups"]
    C -->|no improvement| D["4. Documented cached location"]
    D -->|no location| E["5. Stop retained without coordinates"]
```

- [`geocache/stops_reference.json`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/geocache/stops_reference.json) matches the full key (`council::community::stop`) so generic names like `Church` or `Square` do not mix up villages.
- The shared geocoder reuses sourced postcode results, batches missing postcodes, and retains a documented cached location if a better lookup is unavailable. On later runs it checks whether a postcode-based location can be improved using OpenStreetMap; these requests are rate-limited. Conflicting council points for the same stop identity stop the refresh for review. Some authority scripts still need to adopt this workflow before a full refresh.

## Fixing stop locations

```bash
# Export stops for review, then import explicitly verified fixes
python scripts/manual_geocode.py --export-queue
python scripts/manual_geocode.py --import-queue data/geocoding_review_queue.csv
python scripts/manual_geocode.py --update --authority "Conwy" --community "Capel Curig" --stop "Caffi Siabod" --lat 53.10264 --lon -3.90615 --reviewed-by "Reviewer" --source-reference "https://example.org/map" --accuracy landmark --estimated-radius-m 35 --notes "Checked against council stop map"
```

Location corrections use sources with permission to reuse. Spreadsheet imports require both coordinates, `verified=yes`, `reviewed_by`, `source_reference`, `new_accuracy_tier`, `new_estimated_radius_m` and `verification_notes`. The tier and radius reflect the evidence, not just the fact that the override was reviewed.

Online reviews match the published timetable stop to a reusable location source. The saved notes record the timetable reference, the mapped feature, how the coordinate was chosen and what remains uncertain. AI-assisted reviews are identified in the reviewer field; they do not imply council confirmation or a site visit. A named venue or park can support an approximate location without establishing the vehicle's stopping position.

The [December 2026 review log](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/geocache/location_reviews/2026-12-21.csv) covers every stop identity that still lacked coordinates after the initial two-stop trial. It includes accepted estimates and reasons for leaving other records unlocated. The [saved search results](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/geocache/location_reviews/2026-12-21_searches.json) retain the reusable map evidence and OpenStreetMap attribution.

Most estimates from this review represent a community or wider service area, not an individual stopping place. Named public features sometimes anchor those area estimates; this does not establish that the library visits the feature itself. Road estimates allow for the mapped road's extent. Larger areas have larger recorded uncertainty distances, sometimes several kilometres. Private house calls and housebound visits were excluded from external searches, and their household locations were not inferred. Publicly named schools and care homes were reviewed without changing their published access classifications.

The review also refreshed the Orkney search area against the [mapped council boundary](https://www.openstreetmap.org/relation/375982), as the older rectangle excluded Sanday and Stronsay. A location inside a search area still needs a stop-specific source match.

The [follow-up review](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/geocache/location_reviews/2026-12-21_follow_up.csv) checked the remaining records against council map links, public venue addresses, school and food-premises registers, and open public-transport records. Its [saved evidence](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/geocache/location_reviews/2026-12-21_follow_up_searches.json) records the selected sources and their terms of reuse. Nearby bus stops sometimes provide a community reference; they are not assumed to be mobile-library halts. Combined service areas have broad estimates covering their named parts, not individual stopping places. Private household locations were not inferred, and names that would mix up different places remain unresolved.

After a scraper refresh, `python scripts/manual_geocode.py --apply-overrides` reapplies corrections before affected routes and national files are rebuilt. The build stops if an override has not been applied to an authority file. A saved override can be reapplied after the reported problem is resolved.

The review queue puts locations with plausibility flags or an omitted travel-time problem first, followed by less precise locations. Within each priority it puts larger estimated distances first. An omitted-route note appears against every stop in that route: it does not mean each stop is wrong.
