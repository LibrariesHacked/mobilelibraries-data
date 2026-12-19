"""Unified Routing Engine for Mobile Library Datasets.

Generates route geometries (GeoJSON) and road trip segments (CSV).
Supports:
1. OpenRouteService (driving-hgv profile) when ORS_API_KEY is configured.
2. OSRM (OpenStreetMap driving network) as an open zero-config routing engine.
"""

from __future__ import annotations

import argparse
import collections
import csv
import json
import math
import os
import re
import time
from datetime import date, time as clock_time
from pathlib import Path
from typing import Any

import requests

# Add scripts directory to path to import _common
SCRIPTS_DIR = Path(__file__).resolve().parent
import sys
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
from _common import sanitize_row
from location_overrides import load_overrides, require_applied
from audit_plausibility import travel_time_mismatch
from start_dates import WEEKDAYS, start_issue

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
ROUTES_DIR = DATA_DIR / "routes"
OFFICIAL_ROUTES_DIR = ROUTES_DIR / "official"
ORS_URL = "https://api.openrouteservice.org/v2/directions/driving-hgv/geojson"
DEFAULT_OSRM_URL = "http://router.project-osrm.org/route/v1/driving"
OSRM_URL_BASE = os.environ.get("OSRM_URL", DEFAULT_OSRM_URL)


def route_omission_reason(slug: str, stops: list[dict[str, str]], allow_private_gaps: bool = False) -> str:
    """Identify stop groups that cannot safely be treated as one recurring journey."""
    if any(not (s.get("mobile_name") or s.get("Mobile name") or s.get("mobile") or s.get("Mobile"))
           or not (s.get("route") or s.get("Route")) for s in stops):
        return "A stop has no known vehicle or route label."
    if slug == "east_riding_of_yorkshire" and any(
        (s.get("mobile_name") or s.get("Mobile name")) == "East Riding Mobile Library" for s in stops
    ):
        return "Source does not identify vehicles; week/day labels are synthetic."
    def private_gap(stop: dict[str, str]) -> bool:
        return (allow_private_gaps and (stop.get("type") or stop.get("Type") or "").strip().lower() == "private"
                and not (stop.get("geox") or stop.get("GeoX"))
                and not (stop.get("geoy") or stop.get("GeoY")))

    if any((not (s.get("geox") or s.get("GeoX")) or not (s.get("geoy") or s.get("GeoY")))
           and not private_gap(s) for s in stops):
        return "At least one stop has no coordinates."
    try:
        if any(not math.isfinite(value) or abs(value) > limit
               for s in stops if not private_gap(s)
               for lower, legacy, limit in (("geox", "GeoX", 180), ("geoy", "GeoY", 90))
               for value in [float(s.get(lower) or s.get(legacy) or "")]):
            return "At least one stop has invalid coordinates."
    except ValueError:
        return "At least one stop has invalid coordinates."

    def field(stop: dict[str, str], name: str) -> str:
        return (stop.get(name) or stop.get(name.title()) or "").strip()

    days = {field(s, "day") for s in stops}
    frequencies = {field(s, "frequency") for s in stops}
    if len(days) != 1 or "" in days:
        return "Stops do not share one known weekday."
    if len(frequencies) != 1 or "" in frequencies:
        return "Stops do not share one known recurrence."
    if any(start_issue({name: field(s, name) for name in ("start", "day", "frequency")}) for s in stops):
        return "At least one stop has an invalid recurrence start."

    try:
        starts = [date.fromisoformat(field(s, "start")) for s in stops]
        ends = [date.fromisoformat(field(s, "end")) for s in stops if field(s, "end")]
        times = [(clock_time.fromisoformat(field(s, "arrival")),
                  clock_time.fromisoformat(field(s, "departure")),
                  None if private_gap(s) else float(s.get("geox") or s.get("GeoX") or ""),
                  None if private_gap(s) else float(s.get("geoy") or s.get("GeoY") or "")) for s in stops]
    except ValueError:
        return "A stop has an invalid or missing start date or time."
    if any(WEEKDAYS[start.weekday()] != field(stop, "day") for start, stop in zip(starts, stops)):
        return "At least one stop's start date does not match its weekday."
    if any(arrival > departure for arrival, departure, _, _ in times):
        return "A stop has an invalid time interval."
    if ends and max(starts) > min(ends):
        return "Stops do not have a common active period."

    frequency = next(iter(frequencies))
    weekly = re.fullmatch(r"FREQ=WEEKLY;INTERVAL=([1-9][0-9]*)", frequency)
    if weekly:
        interval = int(weekly.group(1))
        if len({start.toordinal() // 7 % interval for start in starts}) != 1:
            return "Stops have different recurrence phases."
    elif not re.fullmatch(r"FREQ=MONTHLY;BYDAY=[1-5](?:MO|TU|WE|TH|FR|SA|SU)(?:,[1-5](?:MO|TU|WE|TH|FR|SA|SU))*", frequency):
        return "The recurrence cannot be compared safely."

    times.sort(key=lambda item: item[0])
    if any(arrival < previous_departure or
           (arrival == previous_departure and
            (x is None or previous_x is None or (x, y) != (previous_x, previous_y)))
           for (_, previous_departure, previous_x, previous_y), (arrival, _, x, y)
           in zip(times, times[1:])):
        return "Stop times overlap; a single vehicle cannot be established."
    return ""


def route_travel_time_issue(stops: list[dict[str, Any]], trips: list[dict[str, Any]]) -> str:
    """Report strongly implausible estimated travel time between consecutive stops."""
    for origin, destination, trip in zip(stops, stops[1:], trips):
        dep = clock_time.fromisoformat(origin["raw"].get("departure") or origin["raw"].get("Departure"))
        arr = clock_time.fromisoformat(destination["raw"].get("arrival") or destination["raw"].get("Arrival"))
        gap = ((arr.hour - dep.hour) * 60 + arr.minute - dep.minute
               + (arr.second - dep.second) / 60)
        duration = float(trip["duration"]) / 60
        if not math.isfinite(duration) or duration < 0:
            raise ValueError("Invalid routed duration")
        if travel_time_mismatch(gap, duration):
            return (f"Estimated travel from {origin['stop']} to {destination['stop']} takes "
                    f"{duration:.1f} minutes; timetable allows {gap:.1f} minutes.")
    return ""


def haversine_distance(coord1: list[float], coord2: list[float]) -> float:
    """Calculate great-circle distance in metres between two [lon, lat] coordinates."""
    lon1, lat1 = coord1
    lon2, lat2 = coord2
    r = 6371000.0  # Earth radius in metres
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    a = math.sin(delta_phi / 2.0)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0)**2
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return r * c


def polyline_length(coords: list[list[float]]) -> float:
    """Calculate cumulative length of coordinate list in metres."""
    if len(coords) < 2:
        return 0.0
    return sum(haversine_distance(coords[i], coords[i + 1]) for i in range(len(coords) - 1))


def find_nearest_coord_index(pt: list[float], coords: list[list[float]], start_idx: int = 0) -> int:
    """Find index of coordinate in coords closest to pt, starting search from start_idx."""
    best_idx = start_idx
    best_dist = float("inf")
    for idx in range(start_idx, len(coords)):
        d = haversine_distance(pt, coords[idx])
        if d < best_dist:
            best_dist = d
            best_idx = idx
    return best_idx


def route_ors(coords: list[list[float]], api_key: str) -> dict[str, Any] | None:
    """Route coordinates using OpenRouteService driving-hgv profile."""
    headers = {"Authorization": api_key}
    res = requests.post(ORS_URL, json={"coordinates": coords}, headers=headers, timeout=25)
    res_data = res.json()
    if "error" in res_data:
        raise ValueError(f"OpenRouteService error: {res_data['error']}")
    res.raise_for_status()
    return res_data


def route_osrm(coords: list[list[float]], osrm_base: str = OSRM_URL_BASE) -> dict[str, Any] | None:
    """Route coordinates using the OSRM driving engine."""
    coord_str = ";".join(f"{c[0]:.5f},{c[1]:.5f}" for c in coords)
    url = f"{osrm_base}/{coord_str}?overview=full&geometries=geojson&steps=true"
    res = requests.get(url, headers={"User-Agent": "MobileLibrariesRouting/1.0"}, timeout=25)
    data = res.json()
    if data.get("code") in ("NoRoute", "NoSegment") and res.status_code in (200, 400):
        return None
    res.raise_for_status()
    if data.get("code") != "Ok":
        raise ValueError(f"OSRM error: {data.get('code', 'missing response code')}")

    # Normalise OSRM response to ORS-compatible feature structure
    route = data["routes"][0]
    legs = route.get("legs", [])
    if len(legs) != len(coords) - 1:
        raise ValueError(f"OSRM returned {len(legs)} legs for {len(coords)} stops")
    geometry_coords = []

    # Map legs into segments with cumulative step waypoints
    segments = []
    way_points = [0]

    for leg in legs:
        leg_steps = leg.get("steps", [])
        if not leg_steps:
            raise ValueError("OSRM returned a leg without step geometry")
        for step_index, step in enumerate(leg_steps):
            points = step.get("geometry", {}).get("coordinates", [])
            if not points:
                raise ValueError("OSRM returned a step without geometry")
            if geometry_coords and geometry_coords[-1] != points[0]:
                if step_index != 0 or haversine_distance(geometry_coords[-1], points[0]) > 5:
                    raise ValueError("OSRM returned disconnected step geometry")
            geometry_coords.extend(points[1:] if geometry_coords and geometry_coords[-1] == points[0] else points)
        way_points.append(len(geometry_coords) - 1)
        segments.append({
            "distance": round(leg["distance"], 1),
            "duration": round(leg["duration"], 1),
        })

    feature = {
        "type": "Feature",
        "geometry": {"type": "LineString", "coordinates": geometry_coords},
        "properties": {
            "source": "osrm",
            "data_version": data.get("data_version", ""),
            "segments": segments,
            "way_points": way_points,
            "summary": {
                "distance": round(route["distance"], 1),
                "duration": round(route["duration"], 1),
            },
        },
    }
    return {"features": [feature]}


def load_existing_routes(output_geojson: Path, output_csv: Path) -> tuple[dict[tuple[str, str], dict[str, Any]], dict[tuple[str, str], list[dict[str, str]]]]:
    """Loads existing route features and trip rows indexed by (mobile, route)."""
    existing_features = {}
    existing_trips = collections.defaultdict(list)

    if output_geojson.exists():
        with open(output_geojson, mode="r", encoding="utf-8") as f:
            data = json.load(f)
            for feat in data.get("features", []):
                props = feat.get("properties", {})
                mob = props.get("mobile", "")
                rt = props.get("route", "")
                if mob and rt:
                    existing_features[(mob, rt)] = feat

    if output_csv.exists():
        with open(output_csv, mode="r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                mob = row.get("mobile", "")
                rt = row.get("route", "")
                if mob and rt:
                    existing_trips[(mob, rt)].append(row)

    return existing_features, existing_trips


def split_route_stops(stops: list[dict[str, str]]) -> list[list[dict[str, Any]]]:
    sections: list[list[dict[str, Any]]] = [[]]
    for stop in sorted(stops, key=lambda s: s.get("arrival") or s.get("Arrival", "")):
        x = stop.get("GeoX") or stop.get("geox") or ""
        y = stop.get("GeoY") or stop.get("geoy") or ""
        if x and y:
            sections[-1].append({
                "stop": stop.get("Stop") or stop.get("stop") or "",
                "x": round(float(x), 5),
                "y": round(float(y), 5),
                "raw": stop,
            })
        else:
            sections.append([])
    return sections


def verify_routes_for_authority(slug: str) -> list[str]:
    """Verify committed route coverage and stop order without consulting a routing service."""
    issues = []
    routes = collections.defaultdict(list)
    with (DATA_DIR / f"{slug}.csv").open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            mobile = row.get("mobile_name") or row.get("Mobile name") or row.get("mobile") or row.get("Mobile") or ""
            route = row.get("Route") or row.get("route") or ""
            routes[(mobile, route)].append(row)

    features = collections.defaultdict(list)
    geojson = ROUTES_DIR / f"{slug}_routes.geojson"
    trips_file = ROUTES_DIR / f"{slug}_routes.csv"
    omissions_file = ROUTES_DIR / f"{slug}_route_omissions.csv"
    with geojson.open(encoding="utf-8") as file:
        for feature in json.load(file)["features"]:
            props = feature["properties"]
            features[(props["mobile"], props["route"])].append(props)
    trips = collections.defaultdict(list)
    with trips_file.open(encoding="utf-8", newline="") as file:
        for trip in csv.DictReader(file):
            trips[(trip["mobile"], trip["route"])].append(trip)
    omissions = {}
    with omissions_file.open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            key = (row["mobile"], row["route"])
            if key in omissions or not row["reason"].strip():
                issues.append(f"{slug} / {key}: duplicate or empty omission")
            omissions[key] = row["reason"]

    for key in sorted(set(routes) | set(features) | set(trips) | set(omissions)):
        stops = routes.get(key, [])
        if len(stops) < 2:
            if key in features or key in trips or key in omissions:
                issues.append(f"{slug} / {key}: output has no matching stop group")
            continue
        reason = route_omission_reason(slug, stops, allow_private_gaps=True)
        if key in omissions:
            if key in features or key in trips:
                issues.append(f"{slug} / {key}: omitted group also has route output")
            if reason and omissions[key] != reason:
                issues.append(f"{slug} / {key}: omission reason is stale: {reason}")
            continue
        if reason:
            issues.append(f"{slug} / {key}: unsafe route: {reason}")
            continue
        sections = split_route_stops(stops)
        routable = [(index, section) for index, section in enumerate(sections, 1) if len(section) >= 2]
        partial = len(sections) > 1
        props = features.get(key, [])
        if not routable or len(props) != len(routable):
            issues.append(f"{slug} / {key}: missing or incorrect route geometry")
            continue
        if partial:
            if [p.get("section") for p in props] != [index for index, _ in routable] or any(
                p.get("route_status") != "partial" for p in props
            ):
                issues.append(f"{slug} / {key}: partial route sections are not correctly marked")
        elif any(p.get("route_status") == "partial" for p in props):
            issues.append(f"{slug} / {key}: complete route incorrectly marked partial")

        expected = [(a, b) for _, section in routable for a, b in zip(section, section[1:])]
        actual = trips.get(key, [])
        if len(actual) != len(expected):
            issues.append(f"{slug} / {key}: route leg count does not match contiguous stops")
            continue
        for (origin, destination), trip in zip(expected, actual):
            try:
                for endpoint, stop in (("origin", origin), ("destination", destination)):
                    if (trip[f"{endpoint}_stop"] != stop["stop"]
                            or round(float(trip[f"{endpoint}_stop_longitude"]), 5) != stop["x"]
                            or round(float(trip[f"{endpoint}_stop_latitude"]), 5) != stop["y"]):
                        raise ValueError(f"{endpoint} does not match stop order or coordinates")
                travel_issue = route_travel_time_issue([origin, destination], [trip])
                if travel_issue:
                    raise ValueError(travel_issue)
            except (ValueError, KeyError, TypeError) as error:
                issues.append(f"{slug} / {key}: invalid route leg: {error}")
    return issues


def generate_routes_for_authority(
    slug: str,
    force: bool = False,
    engine: str = "auto",
    osrm_url: str = OSRM_URL_BASE,
    force_engine: bool = False,
) -> bool:
    """Generate road geometries and trip segments for slug with per-route change detection.

    Priority:
    1. Uses official council polylines from data/routes/official/<slug>_official_routes.geojson if available.
    2. Otherwise falls back to OSRM / OpenRouteService routing.
    """
    stop_file = DATA_DIR / f"{slug}.csv"
    ROUTES_DIR.mkdir(parents=True, exist_ok=True)
    output_geojson = ROUTES_DIR / f"{slug}_routes.geojson"
    output_csv = ROUTES_DIR / f"{slug}_routes.csv"
    output_omissions = ROUTES_DIR / f"{slug}_route_omissions.csv"

    if not stop_file.exists():
        print(f"Error: {stop_file} does not exist.")
        return False

    api_key = os.environ.get("ORS_API_KEY", "")
    use_ors = (engine == "ors") or (engine == "auto" and bool(api_key))
    engine_name = "OpenRouteService (driving-hgv)" if use_ors else f"OSRM ({osrm_url})"

    # Check for official council route polylines
    official_file = OFFICIAL_ROUTES_DIR / f"{slug}_official_routes.geojson"
    official_map: dict[tuple[str, str], dict[str, Any]] = {}
    if official_file.exists() and not force_engine:
        try:
            with open(official_file, mode="r", encoding="utf-8") as f:
                off_doc = json.load(f)
                for f_feat in off_doc.get("features", []):
                    f_mob = f_feat.get("properties", {}).get("mobile", "")
                    f_rt = f_feat.get("properties", {}).get("route", "")
                    if f_mob and f_rt:
                        official_map[(f_mob, f_rt)] = f_feat
            print(f"[{slug}] Found {len(official_map)} official route polylines in {official_file.name}")
        except (OSError, ValueError, TypeError, AttributeError) as e:
            print(f"[{slug}] Failed to load {official_file}: {e}; existing files were not changed.")
            return False

    routes = collections.defaultdict(list)
    overrides = load_overrides()
    with open(stop_file, mode="r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            require_applied(row, overrides)
            mobile = row.get("mobile_name") or row.get("Mobile name") or row.get("mobile") or row.get("Mobile") or ""
            route = row.get("Route") or row.get("route") or ""
            routes[(mobile, route)].append(row)

    try:
        existing_features, existing_trips = ({}, {}) if force else load_existing_routes(output_geojson, output_csv)
    except (OSError, ValueError, TypeError, AttributeError, csv.Error) as e:
        print(f"[{slug}] Failed to load cached routes: {e}; existing files were not changed.")
        return False

    features = []
    trip_rows = []
    omissions = []
    updated_routes = 0
    reused_routes = 0
    updated_names = False

    work = []
    for (mobile, route) in sorted(routes.keys()):
        stops = routes[(mobile, route)]
        if len(stops) < 2:
            continue
        reason = route_omission_reason(slug, stops, allow_private_gaps=True)
        if reason:
            omissions.append({"mobile": mobile, "route": route, "reason": reason})
            print(f"[{slug}] Omitting {mobile} / {route}: {reason}")
            continue
        sections = split_route_stops(stops)

        partial = len(sections) > 1
        routable = [(index, section) for index, section in enumerate(sections, 1) if len(section) >= 2]
        if not routable:
            if partial:
                reason = "At least one stop has no coordinates."
                omissions.append({"mobile": mobile, "route": route, "reason": reason})
                print(f"[{slug}] Omitting {mobile} / {route}: {reason}")
            continue
        work.extend((mobile, route, section, partial, index) for index, section in routable)

    for mobile, route, valid_stops, partial, section_index in work:
        if any(o["mobile"] == mobile and o["route"] == route for o in omissions):
            continue

        # Priority 1: Use official council route polyline if it contains real road geometry (not straight stop-to-stop lines)
        use_official = False
        if not partial and (mobile, route) in official_map:
            off_feat = official_map[(mobile, route)]
            off_geom = off_feat.get("geometry", {})
            raw_coords = off_geom.get("coordinates", [])
            # Normalise MultiLineString coordinates
            if off_geom.get("type") == "MultiLineString":
                if any(not line for line in raw_coords) or any(
                    first[-1] != second[0] for first, second in zip(raw_coords, raw_coords[1:])
                ):
                    reason = "Official route has disconnected lines; stop-to-stop geometry is uncertain."
                    omissions.append({"mobile": mobile, "route": route, "reason": reason})
                    print(f"[{slug}] Omitting {mobile} / {route}: {reason}")
                    continue
                coords = [pt for sub in raw_coords for pt in sub]
            else:
                coords = raw_coords
            if len(coords) > len(valid_stops) + 2:
                use_official = True

        if use_official:
            curr_idx = 0
            official_trips = []
            reason = ""
            for i in range(len(valid_stops) - 1):
                st_orig = valid_stops[i]
                st_dest = valid_stops[i + 1]
                p_orig = [st_orig["x"], st_orig["y"]]
                p_dest = [st_dest["x"], st_dest["y"]]

                idx1 = find_nearest_coord_index(p_orig, coords, curr_idx)
                idx2 = find_nearest_coord_index(p_dest, coords, idx1)
                curr_idx = idx2

                if (haversine_distance(p_orig, coords[idx1]) > 1000
                        or haversine_distance(p_dest, coords[idx2]) > 1000):
                    reason = "A stop is more than 1 km from the official route; location needs review."
                    break
                if idx2 > idx1:
                    seg_coords = coords[idx1 : idx2 + 1]
                elif p_orig == p_dest:
                    seg_coords = [p_orig, p_dest]
                else:
                    reason = "Cannot identify a distinct official route segment between stops."
                    break

                dist = round(polyline_length(seg_coords), 1)
                dur = round(dist / 11.11)  # ~40 km/h average driving speed

                wkt = "LINESTRING (" + ",".join([f"{c[0]} {c[1]}" for c in seg_coords]) + ")"
                official_trips.append({
                    "WKT": wkt,
                    "destination_stop": st_dest["raw"].get("stop") or st_dest["raw"].get("Stop") or "",
                    "destination_stop_latitude": f"{st_dest['y']:.5f}",
                    "destination_stop_longitude": f"{st_dest['x']:.5f}",
                    "distance": dist,
                    "duration": dur,
                    "mobile": mobile,
                    "origin_stop": st_orig["raw"].get("stop") or st_orig["raw"].get("Stop") or "",
                    "origin_stop_latitude": f"{st_orig['y']:.5f}",
                    "origin_stop_longitude": f"{st_orig['x']:.5f}",
                    "route": route,
                })

            if reason:
                omissions.append({"mobile": mobile, "route": route, "reason": reason})
                print(f"[{slug}] Omitting {mobile} / {route}: {reason}")
                continue
            reason = route_travel_time_issue(valid_stops, official_trips)
            if reason:
                omissions.append({"mobile": mobile, "route": route, "reason": reason})
                print(f"[{slug}] Omitting {mobile} / {route}: {reason}")
                continue
            trip_rows.extend(official_trips)
            feature = {
                "type": "Feature",
                "geometry": off_geom,
                "properties": {
                    "mobile": mobile,
                    "route": route,
                    "source": "official",
                    "authority": off_feat.get("properties", {}).get("authority", slug.replace("_", " ").title()),
                }
            }
            features.append(feature)
            updated_routes += 1
            continue

        # Check if route coordinates are identical to existing routed segments
        is_unchanged = False
        if (not partial and not force and (mobile, route) in existing_features and (mobile, route) in existing_trips
                and existing_features[(mobile, route)].get("properties", {}).get("source") in ("osrm", "ors")
                and existing_features[(mobile, route)].get("properties", {}).get("route_status") != "partial"):
            trips = existing_trips[(mobile, route)]
            if len(trips) == len(valid_stops) - 1:
                coords_match = True
                for i, st in enumerate(valid_stops[:-1]):
                    try:
                        orig_x = round(float(trips[i]["origin_stop_longitude"]), 5)
                        orig_y = round(float(trips[i]["origin_stop_latitude"]), 5)
                        if (orig_x, orig_y) != (st["x"], st["y"]):
                            coords_match = False
                            break
                    except (ValueError, KeyError):
                        coords_match = False
                        break
                if coords_match:
                    try:
                        last_x = round(float(trips[-1]["destination_stop_longitude"]), 5)
                        last_y = round(float(trips[-1]["destination_stop_latitude"]), 5)
                        last_st = valid_stops[-1]
                        if (last_x, last_y) == (last_st["x"], last_st["y"]):
                            is_unchanged = True
                    except (ValueError, KeyError):
                        pass

        if is_unchanged:
            try:
                reason = route_travel_time_issue(valid_stops, existing_trips[(mobile, route)])
            except (ValueError, KeyError, TypeError) as e:
                print(f"[{slug}] Invalid cached route for {mobile} {route}: {e}; existing files were not changed.")
                return False
            if reason:
                omissions.append({"mobile": mobile, "route": route, "reason": reason})
                print(f"[{slug}] Omitting {mobile} / {route}: {reason}")
                continue
            features.append(existing_features[(mobile, route)])
            for i, trip in enumerate(existing_trips[(mobile, route)]):
                if (trip.get("origin_stop"), trip.get("destination_stop")) != (
                    valid_stops[i]["stop"], valid_stops[i + 1]["stop"]
                ):
                    updated_names = True
                trip_rows.append({
                    **trip,
                    "origin_stop": valid_stops[i]["stop"],
                    "destination_stop": valid_stops[i + 1]["stop"],
                })
            reused_routes += 1
            continue

        # Route coordinates have changed (or route is new/forced) -> regenerate route
        coords = [[st["x"], st["y"]] for st in valid_stops]
        try:
            print(f"  [{slug}] Routing '{route}' ({len(coords)} stops) via {engine_name}...")
            if use_ors:
                res_data = route_ors(coords, api_key)
            else:
                res_data = route_osrm(coords, osrm_base=osrm_url)

            if res_data is None:
                reason = "Routing service could not find a road route between these stops."
                omissions.append({"mobile": mobile, "route": route, "reason": reason})
                print(f"[{slug}] Omitting {mobile} / {route}: {reason}")
                continue

            if not res_data.get("features"):
                raise ValueError("Routing service returned no features")
            feature = res_data["features"][0]
            feature["properties"]["mobile"] = mobile
            feature["properties"]["route"] = route
            if partial:
                feature["properties"]["route_status"] = "partial"
                feature["properties"]["section"] = section_index
            if use_ors:
                feature["properties"]["source"] = "ors"

            waypoints = feature["properties"].get("way_points", [])
            segments = feature["properties"].get("segments", [])
            geometry_coords = feature["geometry"]["coordinates"]
            if any(len(point) != 2 or not all(isinstance(value, (int, float)) and math.isfinite(value)
                                              for value in point)
                   or abs(point[0]) > 180 or abs(point[1]) > 90 for point in geometry_coords):
                raise ValueError("Routing service returned invalid coordinates")
            if (len(segments) != len(valid_stops) - 1 or len(waypoints) != len(valid_stops)
                    or any(not isinstance(index, int) or index < 0 or index >= len(geometry_coords) for index in waypoints)
                    or any(a > b for a, b in zip(waypoints, waypoints[1:]))):
                raise ValueError("Routing service returned inconsistent leg boundaries")
            if any(haversine_distance(geometry_coords[index], [stop["x"], stop["y"]]) > 1000
                   for index, stop in zip(waypoints, valid_stops)):
                reason = "A stop is more than 1 km from its snapped road position; location needs review."
                omissions.append({"mobile": mobile, "route": route, "reason": reason})
                print(f"[{slug}] Omitting {mobile} / {route}: {reason}")
                continue

            routed_trips = []
            for i in range(len(segments)):
                if i + 1 >= len(valid_stops):
                    break
                origin = valid_stops[i]["raw"]
                destination = valid_stops[i + 1]["raw"]

                # Determine coordinate slice for this segment
                if i < len(waypoints) and i + 1 < len(waypoints):
                    start_idx = waypoints[i]
                    end_idx = min(len(geometry_coords), waypoints[i + 1] + 1)
                    segment_coords = geometry_coords[start_idx:end_idx]
                else:
                    segment_coords = geometry_coords

                if len(segment_coords) < 2:
                    if len(segment_coords) == 1 and segments[i].get("distance", 0) == 0:
                        segment_coords = [segment_coords[0], segment_coords[0]]
                    else:
                        raise ValueError(f"Invalid geometry for leg {i + 1}")

                wkt_linestring = "LINESTRING (" + ",".join([f"{c[0]} {c[1]}" for c in segment_coords]) + ")"

                routed_trips.append({
                    "WKT": wkt_linestring,
                    "destination_stop": destination.get("Stop") or destination.get("stop") or "",
                    "destination_stop_latitude": f"{valid_stops[i + 1]['y']:.5f}",
                    "destination_stop_longitude": f"{valid_stops[i + 1]['x']:.5f}",
                    "distance": segments[i].get("distance", 0),
                    "duration": segments[i].get("duration", 0),
                    "mobile": mobile,
                    "origin_stop": origin.get("Stop") or origin.get("stop") or "",
                    "origin_stop_latitude": f"{valid_stops[i]['y']:.5f}",
                    "origin_stop_longitude": f"{valid_stops[i]['x']:.5f}",
                    "route": route,
                })

            reason = route_travel_time_issue(valid_stops, routed_trips)
            if reason:
                omissions.append({"mobile": mobile, "route": route, "reason": reason})
                print(f"[{slug}] Omitting {mobile} / {route}: {reason}")
                continue
            features.append(feature)
            trip_rows.extend(routed_trips)
            updated_routes += 1
            time.sleep(0.35 if not use_ors else 1.5)
        except (requests.RequestException, ValueError, KeyError, TypeError, IndexError) as e:
            print(f"[{slug}] Routing failed for {mobile} {route}: {e}; existing files were not changed.")
            return False

    omitted_keys = {(o["mobile"], o["route"]) for o in omissions}
    features = [f for f in features if (f["properties"]["mobile"], f["properties"]["route"]) not in omitted_keys]
    trip_rows = [t for t in trip_rows if (t["mobile"], t["route"]) not in omitted_keys]
    omissions.sort(key=lambda o: (o["mobile"], o["route"]))
    retained_keys = {(f["properties"]["mobile"], f["properties"]["route"]) for f in features}
    cached_keys = set(existing_features) | set(existing_trips)
    if output_omissions.exists():
        with output_omissions.open(mode="r", encoding="utf-8", newline="") as f:
            cached_omissions = list(csv.DictReader(f))
    else:
        cached_omissions = None
    if (updated_routes == 0 and not updated_names and retained_keys == cached_keys
            and output_geojson.exists() and output_csv.exists() and cached_omissions == omissions
            and not force):
        print(f"[{slug}] Up to date: all {reused_routes} routes unchanged.")
        return True

    with open(output_geojson, mode="w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": features}, f, indent=2)

    fieldnames = [
        "WKT", "destination_stop", "destination_stop_latitude", "destination_stop_longitude",
        "distance", "duration", "mobile", "origin_stop", "origin_stop_latitude",
        "origin_stop_longitude", "route",
    ]
    with open(output_csv, mode="w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows([sanitize_row(t) for t in trip_rows])

    with open(output_omissions, mode="w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["mobile", "route", "reason"], lineterminator="\n")
        writer.writeheader()
        writer.writerows(omissions)

    print(f"[{slug}] Saved {len(features)} route geometries "
          f"({updated_routes} updated, {reused_routes} unchanged); {len(omissions)} omitted.")
    return True


def combine_routes() -> None:
    """Combines all authority route GeoJSONs and CSVs into nationwide UK datasets:
    - data/uk_mobile_library_routes.geojson
    - data/uk_mobile_library_routes.csv
    """
    slug_to_auth = {}
    services_file = DATA_DIR.parent / "services.csv"
    if services_file.exists():
        with open(services_file, mode="r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                slug = row.get("dataset_slug")
                if slug and row.get("status") != "Dissolved Historic Council":
                    slug_to_auth[slug] = {
                        "name": row.get("local_authority", ""),
                        "code": row.get("local_authority_code", ""),
                    }

    geojson_files = sorted(ROUTES_DIR.glob("*_routes.geojson"))
    csv_files = sorted(ROUTES_DIR.glob("*_routes.csv"))

    csv_slugs = {p.name.removesuffix("_routes.csv") for p in csv_files if not p.name.startswith("uk_")}
    geojson_slugs = {p.name.removesuffix("_routes.geojson") for p in geojson_files if not p.name.startswith("uk_")}
    if csv_slugs != geojson_slugs:
        raise ValueError(f"Route output files do not match: missing GeoJSON for {sorted(csv_slugs - geojson_slugs)}; "
                         f"missing CSV for {sorted(geojson_slugs - csv_slugs)}")

    all_omissions = []
    for cf in csv_files:
        if cf.name.startswith("uk_"):
            continue
        slug = cf.name.removesuffix("_routes.csv")
        omission_file = ROUTES_DIR / f"{slug}_route_omissions.csv"
        if not omission_file.exists():
            raise ValueError(f"Missing route omission report {omission_file}; regenerate {slug} first")
        with omission_file.open(mode="r", encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                all_omissions.append({"dataset_slug": slug, **row})

    all_features = []
    for gf in geojson_files:
        if gf.name.startswith("uk_"):
            continue
        slug = gf.name.replace("_routes.geojson", "")
        auth_info = slug_to_auth.get(slug, {"name": slug.replace("_", " ").title(), "code": ""})
        try:
            with open(gf, mode="r", encoding="utf-8") as f:
                data = json.load(f)
                for feat in data.get("features", []):
                    feat_copy = dict(feat)
                    feat_copy["properties"] = dict(feat.get("properties", {}))
                    feat_copy["properties"]["local_authority"] = auth_info["name"]
                    feat_copy["properties"]["local_authority_code"] = auth_info["code"]
                    all_features.append(feat_copy)
        except (OSError, ValueError, TypeError, KeyError) as e:
            raise ValueError(f"Failed to read {gf.name}: {e}") from e

    out_geojson = DATA_DIR / "uk_mobile_library_routes.geojson"
    all_trips = []
    fieldnames = [
        "local_authority", "local_authority_code", "mobile", "route",
        "origin_stop", "origin_stop_latitude", "origin_stop_longitude",
        "destination_stop", "destination_stop_latitude", "destination_stop_longitude",
        "distance", "duration", "WKT",
    ]
    for cf in csv_files:
        if cf.name.startswith("uk_"):
            continue
        slug = cf.name.replace("_routes.csv", "")
        auth_info = slug_to_auth.get(slug, {"name": slug.replace("_", " ").title(), "code": ""})
        try:
            with open(cf, mode="r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    row["local_authority"] = auth_info["name"]
                    row["local_authority_code"] = auth_info["code"]
                    all_trips.append(row)
        except (OSError, ValueError, TypeError, KeyError, csv.Error) as e:
            raise ValueError(f"Failed to read {cf.name}: {e}") from e

    with open(out_geojson, mode="w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": all_features}, f, separators=(",", ":"))
    print(f"✓ Combined {len(all_features)} routes into {out_geojson.name}")

    out_csv = DATA_DIR / "uk_mobile_library_routes.csv"
    with open(out_csv, mode="w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows([sanitize_row(t) for t in all_trips])
    print(f"✓ Combined {len(all_trips)} trip legs into {out_csv.name}")

    out_omissions = DATA_DIR / "uk_mobile_library_route_omissions.csv"
    with out_omissions.open(mode="w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["dataset_slug", "mobile", "route", "reason"], lineterminator="\n")
        writer.writeheader()
        writer.writerows(all_omissions)
    print(f"✓ Reported {len(all_omissions)} omitted routes in {out_omissions.name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate routes for mobile library datasets.")
    parser.add_argument("--authority", "-a", help="Dataset slug (e.g. shropshire, north_somerset)")
    parser.add_argument("--all", action="store_true", help="Generate routes for all datasets in data/")
    parser.add_argument("--combine", action="store_true", help="Combine existing route files into UK datasets")
    parser.add_argument("--verify", action="store_true", help="Verify committed route coverage and stop order offline")
    parser.add_argument("--force", "-f", action="store_true", help="Force regenerate existing route files")
    parser.add_argument("--engine", choices=["auto", "ors", "osrm"], default="auto", help="Routing engine")
    parser.add_argument("--osrm-url", default=OSRM_URL_BASE, help=f"Custom OSRM routing endpoint (default: {DEFAULT_OSRM_URL})")
    parser.add_argument("--force-engine", action="store_true", help="Force synthetic engine routing even if official council polylines exist")
    args = parser.parse_args()

    if args.verify:
        slugs = [args.authority] if args.authority else [
            p.stem for p in sorted(DATA_DIR.glob("*.csv"))
            if not (p.name.startswith(("uk_", "library-services")) or p.stem.endswith("_routes")
                    or "review_queue" in p.name)
        ]
        issues = []
        for slug in slugs:
            try:
                issues.extend(verify_routes_for_authority(slug))
            except (OSError, ValueError, KeyError, TypeError, csv.Error) as error:
                issues.append(f"{slug}: cannot verify route files: {error}")
        if issues:
            for issue in issues:
                print(issue)
            sys.exit(1)
        print(f"✓ Verified committed routes for {len(slugs)} authorities without a routing service.")
    elif args.authority:
        success = generate_routes_for_authority(
            args.authority,
            force=args.force,
            engine=args.engine,
            osrm_url=args.osrm_url,
            force_engine=args.force_engine,
        )
        if not success:
            sys.exit(1)
    elif args.combine:
        combine_routes()
    elif args.all:
        failed = []
        for p in sorted(DATA_DIR.glob("*.csv")):
            if (
                p.name.startswith("uk_")
                or p.stem.endswith("_routes")
                or p.name.startswith("library-services")
                or "review_queue" in p.name
            ):
                continue
            success = generate_routes_for_authority(
                p.stem,
                force=args.force,
                engine=args.engine,
                osrm_url=args.osrm_url,
                force_engine=args.force_engine,
            )
            if not success:
                failed.append(p.stem)
        if failed:
            print(f"Routing failed for: {', '.join(failed)}; national routes were not combined.")
            sys.exit(1)
        combine_routes()
    else:
        parser.print_help()
