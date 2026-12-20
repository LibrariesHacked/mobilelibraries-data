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

For national rebuilds, use the local OSRM setup below. It avoids relying on the public demonstration server. Pass `--engine osrm` explicitly so an `ORS_API_KEY` in the environment does not select a different engine.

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

Install OSRM's command-line tools and car profile, then work in a directory outside this repository with enough disk space and memory. Download Geofabrik's Britain and Ireland extract and its checksum:

```bash
curl -fLO https://download.geofabrik.de/europe/britain-and-ireland-latest.osm.pbf
curl -fLO https://download.geofabrik.de/europe/britain-and-ireland-latest.osm.pbf.md5
```

Compare the downloaded file's MD5 with the published checksum before continuing (for example, `md5 -q britain-and-ireland-latest.osm.pbf` on macOS). If they differ, do not build routes from it. Record the extract date and OSRM version with the release. Replace `/path/to/car.lua` below with the installed OSRM car profile:

```bash
osrm-extract -p /path/to/car.lua britain-and-ireland-latest.osm.pbf
osrm-partition britain-and-ireland-latest.osrm
osrm-customize britain-and-ireland-latest.osrm
osrm-routed --algorithm mld --ip 127.0.0.1 --port 5099 britain-and-ireland-latest.osrm
```

Leave that process running while building routes. In another terminal, from the repository, follow the [refresh workflow](usage.md#2-rebuild-routes-and-check-the-data). Use `--all` to route all councils. Add `--force` to recalculate cached routes when deliberately updating the road map; otherwise unchanged routes may be reused from an earlier extract. Stop the local server when finished.

## Outputs

- **`data/routes/<council>_routes.csv`** / **`.geojson`**: Per-council road legs and route lines.
- **`data/routes/official/`**: Council route lines (`*_official_routes.geojson`) and service areas (`*_official_route_areas.geojson`).
- **`data/uk_mobile_library_routes.csv`**: Combined road legs.
- **`data/uk_mobile_library_routes.geojson`**: Combined route lines.
- **`data/uk_mobile_library_route_omissions.csv`**: Groups omitted and the reason for each omission.
