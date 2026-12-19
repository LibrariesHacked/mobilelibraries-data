# Driving routes between stops

[`scripts/routing.py`](../scripts/routing.py) builds road lines, distances (metres), and driving times (seconds) between stops on each route.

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

* **Official lines:** Stored in [`data/routes/official/`](../data/routes/official/) (`*_official_routes.geojson`) when councils publish real road geometry.
* **Estimated road routing:** Uses **OSRM**'s car profile (`http://router.project-osrm.org/route/v1/driving`, or `--osrm-url` / `OSRM_URL`) or **OpenRouteService** HGV (`ORS_API_KEY`). Neither establishes the actual vehicle path or guarantees vehicle-specific restrictions.

For national rebuilds, use the local OSRM setup below. It avoids relying on
the public demonstration server. Pass `--engine osrm` explicitly so an
`ORS_API_KEY` in the environment does not select a different engine.

Cached routes with a known routing source reuse their geometry when stop coordinates and order are unchanged, while updating stop names in the trip rows. Older cached routes without source metadata are recalculated because their leg boundaries may be incorrect. Routing failures leave the authority's existing files unchanged and cause the command to fail.

OSRM occasionally reports slightly different snapped points on either side of a waypoint. Differences of up to 5 m are joined in the line; larger gaps and disconnected steps fail routing for investigation.

Routes are only generated when their stops have a common day and recurrence phase, and non-overlapping visit times. An unlocated private visit splits a validated group into separate sections: only consecutive located stops are routed, never across the gap. A section needs at least two stops. Partial GeoJSON features have `route_status: partial` and a `section` number; their legs contribute to totals, but do not represent the whole journey. Official and cached whole-route geometry is not reused for these groups. An unlocated public stop still causes the whole group to be omitted. Located private venues remain routable. Different stop exceptions can still change a particular day's journey; the line is an estimated regular route, not a record of actual travel. East Riding's week/day labels are calculated by its scraper and do not identify individual vehicles, so those groups are omitted until source evidence establishes the vehicles. These checks do not prove that other published route labels identify a single vehicle.

Groups that cannot safely be routed, routes the engine cannot connect, and routes whose stop coordinates snap more than 1 km from the road network are listed in `data/routes/<council>_route_omissions.csv` and `data/uk_mobile_library_route_omissions.csv`. Routes are also omitted when estimated driving time exceeds the timetable gap by both 20 minutes and 1.8 times (and is over 12 minutes). The gap includes any scheduled breaks between stops; no extra break is assumed. These are review flags, not proof that a stop or timetable is wrong; road routing times are estimates. Stop and timetable records are retained. The national route combiner requires the per-council omission reports so it cannot silently drop them.

Gaps between visits may include breaks, refuelling or other unlisted activity;
they are not assumed to be uninterrupted driving. No break duration is
invented. Where estimated driving alone exceeds the available gap, the
omission remains a review flag, not proof of an error.

If any routable section fails a routing or plausibility check, the entire group is omitted rather than publishing an incomplete subset without explaining the additional gap. The briefing counts partial groups separately from omitted groups.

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

Install OSRM's command-line tools and car profile, then work in a directory
outside this repository with enough disk space and memory. Download
Geofabrik's Britain and Ireland extract and its checksum:

```bash
curl -fLO https://download.geofabrik.de/europe/britain-and-ireland-latest.osm.pbf
curl -fLO https://download.geofabrik.de/europe/britain-and-ireland-latest.osm.pbf.md5
```

Compare the downloaded file's MD5 with the published checksum before
continuing (for example, `md5 -q britain-and-ireland-latest.osm.pbf` on macOS).
If they differ, do not build routes from it. Record the extract date and OSRM
version with the release. Replace `/path/to/car.lua` below with the installed
OSRM car profile:

```bash
osrm-extract -p /path/to/car.lua britain-and-ireland-latest.osm.pbf
osrm-partition britain-and-ireland-latest.osrm
osrm-customize britain-and-ireland-latest.osrm
osrm-routed --algorithm mld --ip 127.0.0.1 --port 5099 britain-and-ireland-latest.osrm
```

Leave that process running while building routes. In another terminal, from
the repository, run:

```bash
python scripts/routing.py --authority somerset --engine osrm --osrm-url http://127.0.0.1:5099/route/v1/driving
python scripts/combine.py
python scripts/validate.py
```

Use the relevant council slug, or `--all` instead of `--authority somerset`.
Add `--force` to recalculate cached routes when deliberately updating the road
map; otherwise unchanged routes may be reused from an earlier extract. Stop
the local server when finished. The last national rebuild used the Geofabrik
extract dated 17 December 2026; see the [checkpoint](accuracy-audit-checkpoint.md).

## Outputs

* **`data/routes/<council>_routes.csv`** / **`.geojson`**: Per-council road legs and route lines.
* **`data/routes/official/`**: Council route lines (`*_official_routes.geojson`) and service areas (`*_official_route_areas.geojson`).
* **`data/uk_mobile_library_routes.csv`**: Combined road legs.
* **`data/uk_mobile_library_routes.geojson`**: Combined route lines.
* **`data/uk_mobile_library_route_omissions.csv`**: Groups omitted and the reason for each omission.
