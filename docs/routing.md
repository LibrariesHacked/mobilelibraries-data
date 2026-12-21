---
layout: page
---

# Driving routes between stops

[`scripts/routing.py`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/scripts/routing.py) builds road lines, distances (metres) and driving times (seconds) between stops. These are not records of actual journeys.

## How routes are built

```mermaid
flowchart TD
    A["Sort stops by arrival time per vehicle and route"] --> B{"Official council map line exists?"}
    B -->|Yes| C["Slice official line between stops ('source': 'official')"]
    B -->|No| D{"Stop order cached and unchanged?"}
    D -->|Yes| E["Reuse saved route line"]
    D -->|No| F["Calculate road route via OSRM or OpenRouteService HGV"]
    C --> G["Write data/routes/<council>_routes.csv & .geojson"]
    E --> G
    F --> G
```

- **Official lines:** Stored in [`data/routes/official/`](https://github.com/LibrariesHacked/mobilelibraries-data/tree/main/data/routes/official/) (`*_official_routes.geojson`) when councils publish real road geometry.
- **Estimated road routing:** Uses **OSRM**'s car profile (`http://router.project-osrm.org/route/v1/driving`, or `--osrm-url` / `OSRM_URL`) or **OpenRouteService** HGV (`ORS_API_KEY`). Neither establishes the actual vehicle path or guarantees vehicle-specific restrictions.

For national rebuilds, the local OSRM setup below avoids relying on the public demonstration server. The explicit `--engine osrm` option prevents an `ORS_API_KEY` in the environment from selecting a different engine.

Cached routes with a known routing source reuse their geometry when stop coordinates and order are unchanged, while updating stop names in the trip rows. Older cached routes without source metadata are recalculated because their leg boundaries may be incorrect. Routing failures leave the authority's existing files unchanged and cause the command to fail.

OSRM occasionally reports slightly different snapped points on either side of a waypoint. Differences of up to 5 m are joined in the line; larger gaps and disconnected steps fail routing for investigation.

Stops must share a day and recurrence phase, with no overlapping visits. Different exceptions can still change a particular day's journey.

An unlocated private visit splits a valid group into sections of at least two consecutive located stops; journeys across the gap are not routed. Partial GeoJSON features have `route_status: partial` and a `section` number. Their legs contribute to totals but do not represent the whole journey; official and cached whole-route geometry is not reused. An unlocated public stop causes the whole group to be omitted. Located private venues remain routable.

Omission reports list groups that cannot safely be routed, cannot be connected, or have stops that snap more than 1 km from the road network. They also list routes where estimated driving time exceeds the timetable gap by both 20 minutes and 1.8 times (and is over 12 minutes). The gap includes scheduled breaks; no extra break is assumed. These are review flags, not proof of errors. If any section fails, the whole group is omitted; its stop and timetable records remain. The national combiner requires per-council omission reports. The [briefing](briefing.md) counts partial and omitted groups separately.

## Commands

```bash
python scripts/routing.py --authority lancashire          # Route one council
python scripts/routing.py --all                         # Route all councils and combine
python scripts/routing.py --combine                     # Combine existing route files
python scripts/routing.py --verify                      # Check committed routes offline
python scripts/routing.py --authority somerset --force  # Recalculate cached routes
python scripts/routing.py --authority lancashire --force-engine  # Ignore official map lines
```

## Using local OSRM

Local routing uses OSRM's command-line tools and car profile, with enough disk space and memory for Geofabrik's Britain and Ireland extract. The following commands show a download of the extract and its checksum in a directory outside this repository:

```bash
curl -fLO https://download.geofabrik.de/europe/britain-and-ireland-latest.osm.pbf
curl -fLO https://download.geofabrik.de/europe/britain-and-ireland-latest.osm.pbf.md5
```

The downloaded file's MD5 is compared with the published checksum before routing (for example, using `md5 -q britain-and-ireland-latest.osm.pbf` on macOS). A mismatch means the extract is not used. The extract date and OSRM version are recorded with the release. In the following example, `/path/to/car.lua` represents the installed OSRM car profile:

```bash
osrm-extract -p /path/to/car.lua britain-and-ireland-latest.osm.pbf
osrm-partition britain-and-ireland-latest.osrm
osrm-customize britain-and-ireland-latest.osrm
osrm-routed --algorithm mld --ip 127.0.0.1 --port 5099 britain-and-ireland-latest.osrm
```

The local server runs while routes are built using the [refresh workflow](usage.md#2-rebuild-routes-and-check-the-data). The `--all` option routes all councils. The `--force` option recalculates cached routes when the road map is deliberately updated; otherwise unchanged routes may be reused from an earlier extract. The local server can be stopped after routing.

## Outputs

- **`data/routes/<council>_routes.csv`** / **`.geojson`**: Per-council road legs and route lines.
- **`data/routes/official/`**: Council route lines (`*_official_routes.geojson`) and service areas (`*_official_route_areas.geojson`).
- **`data/uk_mobile_library_routes.csv`**: Combined road legs.
- **`data/uk_mobile_library_routes.geojson`**: Combined route lines.
- **`data/uk_mobile_library_route_omissions.csv`**: Groups omitted and the reason for each omission.
