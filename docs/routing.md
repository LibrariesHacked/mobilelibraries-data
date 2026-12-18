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
* **Estimated road routing:** Uses **OSRM** (`http://router.project-osrm.org/route/v1/driving`, or `--osrm-url` / `OSRM_URL`) or **OpenRouteService** HGV (`ORS_API_KEY`) to avoid low bridges and weight limits.

Cached routes reuse their geometry when stop coordinates and order are unchanged, while updating stop names in the trip rows. Routing failures leave the authority's existing files unchanged and cause the command to fail. A December 2026 audit found that older OSRM trip geometries may have incorrect leg boundaries; unchanged cached routes retain those old geometries until regenerated.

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
* **`data/uk_mobile_library_routes.csv`**: **7,156** road legs across **54** active services (**43,389.0 km**, **908.2 hrs**). 66 legs over 50 km (5,441.3 km) are flagged as likely mis-located stops.
* **`data/uk_mobile_library_routes.geojson`**: **1206** combined route lines.
