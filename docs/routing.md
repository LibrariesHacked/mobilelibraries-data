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

Cached routes with a known routing source reuse their geometry when stop coordinates and order are unchanged, while updating stop names in the trip rows. Older cached routes without source metadata are recalculated because their leg boundaries may be incorrect. Routing failures leave the authority's existing files unchanged and cause the command to fail.

OSRM occasionally reports slightly different snapped points on either side of a waypoint. Differences of up to 5 m are joined in the line; larger gaps and disconnected steps fail routing for investigation.

Routes are only generated when their stops have coordinates, a common day and recurrence phase, and non-overlapping visit times. Different stop exceptions can still change a particular day's journey; the line is an estimated regular route, not a record of actual travel. East Riding's week/day labels are calculated by its scraper and do not identify individual vehicles, so those groups are omitted until source evidence establishes the vehicles. These checks do not prove that other published route labels identify a single vehicle.

Groups that cannot safely be routed, routes the engine cannot connect, and routes whose stop coordinates snap more than 1 km from the road network are listed in `data/routes/<council>_route_omissions.csv` and `data/uk_mobile_library_route_omissions.csv`. Routes are also omitted when estimated driving time exceeds the timetable gap by both 10 minutes and 1.8 times (and is over 12 minutes), using the existing plausibility-audit threshold. These are review flags, not proof that a stop or timetable is wrong; road routing times are estimates. Stop and timetable records are retained. The national route combiner requires the per-council omission reports so it cannot silently drop them.

## Commands

```bash
python scripts/routing.py --authority lancashire          # Route one council
python scripts/routing.py --all                         # Route all councils and combine
python scripts/routing.py --combine                     # Combine existing route files
python scripts/routing.py --authority somerset --force  # Recalculate cached routes
python scripts/routing.py --authority lancashire --force-engine  # Ignore official map lines
```

## Outputs

* **`data/routes/<council>_routes.csv`** / **`.geojson`**: Per-council road legs and route lines.
* **`data/routes/official/`**: Council route lines (`*_official_routes.geojson`) and service areas (`*_official_route_areas.geojson`).
* **`data/uk_mobile_library_routes.csv`**: Combined road legs.
* **`data/uk_mobile_library_routes.geojson`**: Combined route lines.
* **`data/uk_mobile_library_route_omissions.csv`**: Groups omitted and the reason for each omission.
