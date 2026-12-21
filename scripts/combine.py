"""
Aggregates all individual local authority mobile library stop datasets
into a single nationwide dataset:
- data/uk_mobile_library_stops.csv
- data/uk_mobile_library_stops.geojson
"""

import csv
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

# Add scripts directory to path to import _common
SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
from _common import sanitize_row
from location_overrides import find_override, load_overrides, require_applied, stop_key

csv.field_size_limit(10_000_000)

DATA_DIR = Path(__file__).resolve().parent.parent / 'data'
ROOT_DIR = Path(__file__).resolve().parent.parent
SERVICES_CSV = ROOT_DIR / 'services.csv'
SCHEMA_PATH = ROOT_DIR / 'schemas' / 'mobile-library-stops.json'
OUTPUT_CSV = DATA_DIR / 'uk_mobile_library_stops.csv'
OUTPUT_GEOJSON = DATA_DIR / 'uk_mobile_library_stops.geojson'
OUTPUT_ACCURACY_CSV = DATA_DIR / 'uk_mobile_library_stops_accuracy.csv'
SUMMARY_JSON = DATA_DIR / 'summary.json'
ROUTES_CSV = DATA_DIR / 'uk_mobile_library_routes.csv'
ROUTES_GEOJSON = DATA_DIR / 'uk_mobile_library_routes.geojson'
ROUTE_OMISSIONS_CSV = DATA_DIR / 'uk_mobile_library_route_omissions.csv'
REF_SERVICES_CSV = DATA_DIR / 'library-services.csv'
MANUAL_PINS_FILE = ROOT_DIR / 'geocache' / 'manual_pins.json'
STOPS_REF_FILE = ROOT_DIR / 'geocache' / 'stops_reference.json'
POSTCODE_RADII_FILE = ROOT_DIR / 'geocache' / 'postcode_radii.json'
POSTCODE_CENTROIDS_FILE = ROOT_DIR / 'geocache' / 'postcode_centroids.json'
GIS_VERIFIED_FILE = ROOT_DIR / 'geocache' / 'gis_verified_stops.json'

# A coordinate shared by this many distinct stops in one council is a fallback point, not a stop location
SHARED_POINT_MIN_STOPS = 5
# A coordinate further than this from its own postcode centroid was not derived from that postcode
POSTCODE_MISMATCH_M = 2000
# Routed legs longer than this usually mean a mis-located stop; reported separately in the summary
LONG_LEG_M = 50000


def normalise_key(text):
    """Lowercase text and strip non-alphanumeric characters."""
    if not text:
        return ""
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


def load_json_dict(path):
    """Load a JSON dictionary file if present."""
    if path.exists():
        try:
            return json.loads(path.read_text(encoding='utf-8'))
        except Exception:
            pass
    return {}


def haversine_m(lon1, lat1, lon2, lat2):
    """Great-circle distance in metres."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(a))


def evidence_key(row):
    """Stop key plus coordinates, matching geocache/gis_verified_stops.json."""
    auth = row.get("local_authority") or row.get("Local authority", "")
    comm = row.get("community") or row.get("Community", "")
    stop = row.get("stop") or row.get("Stop", "")
    try:
        x = float(row.get("geox") or row.get("GeoX") or "")
        y = float(row.get("geoy") or row.get("GeoY") or "")
    except ValueError:
        return ""
    return f"{normalise_key(auth)}::{normalise_key(comm)}::{normalise_key(stop)}@{x:.5f},{y:.5f}"


def matching_coordinates(row, entry):
    if not isinstance(entry, dict):
        return False
    try:
        return all(round(float(row.get(field) or row.get(legacy)), 5) ==
                   round(float(entry[field]), 5)
                   for field, legacy in (("geox", "GeoX"), ("geoy", "GeoY")))
    except (KeyError, TypeError, ValueError):
        return False


def matching_reference(row, ref_stops, key):
    entry = ref_stops.get(key)
    if matching_coordinates(row, entry) and entry.get("source") == "council_gis":
        return entry
    postcode = row.get("postcode") or row.get("Postcode") or ""
    if postcode:
        postcode_entry = ref_stops.get(f"{key}@postcode:{normalise_key(postcode)}")
        if matching_coordinates(row, postcode_entry):
            return postcode_entry
    if matching_coordinates(row, entry):
        return entry
    return ref_stops.get(evidence_key(row), entry)


def coordinate_provenance(row, manual_pins, ref_stops):
    """Return recorded coordinate method and evidence, not an inferred accuracy tier."""
    if not (row.get("geox") or row.get("GeoX") or "").strip() or not (row.get("geoy") or row.get("GeoY") or "").strip():
        return "unlocated", ""
    auth = row.get("local_authority") or row.get("Local authority", "")
    comm = row.get("community") or row.get("Community", "")
    stop = row.get("stop") or row.get("Stop", "")
    route = row.get("route") or row.get("Route", "")
    key = "::".join(normalise_key(v) for v in (auth, comm, stop))
    pin = find_override(manual_pins, auth, comm, stop, route)
    if matching_coordinates(row, pin):
        return "manual_override", pin["source_reference"]
    ref = matching_reference(row, ref_stops, key)
    if (matching_coordinates(row, ref) and isinstance(ref.get("source"), str)
            and ref["source"].strip() and isinstance(ref.get("source_url"), str)
            and ref["source_url"].strip()):
        return ref["source"], ref["source_url"]
    return "source_review_pending", ""


def find_shared_points(rows):
    """Map (authority, lon, lat) -> (distinct stops, distinct communities) where many stops share one point."""
    groups = defaultdict(set)
    for r in rows:
        auth = r.get("local_authority") or r.get("Local authority", "")
        x = (r.get("geox") or r.get("GeoX") or "").strip()
        y = (r.get("geoy") or r.get("GeoY") or "").strip()
        if x and y:
            comm = (r.get("community") or r.get("Community", "")).strip().lower()
            stop = (r.get("stop") or r.get("Stop", "")).strip().lower()
            groups[(auth, x, y)].add((comm, stop))
    return {
        k: (len(v), len({c for c, _ in v}))
        for k, v in groups.items() if len(v) >= SHARED_POINT_MIN_STOPS
    }


def determine_accuracy(row, manual_pins, ref_stops=None, gis_verified=None, shared_points=None, pc_centroids=None):
    """Classify stop into honest accuracy tier, source, estimated error radius, and verified flag."""
    auth = row.get("local_authority") or row.get("Local authority", "")
    comm = row.get("community") or row.get("Community", "")
    stop = row.get("stop") or row.get("Stop", "")
    pc = (row.get("postcode") or row.get("Postcode") or "").strip().upper()

    auth_k = normalise_key(auth)
    comm_k = normalise_key(comm)
    stop_k = normalise_key(stop)
    full_k = f"{auth_k}::{comm_k}::{stop_k}"

    if not (row.get("geox") or row.get("GeoX") or "").strip() or not (row.get("geoy") or row.get("GeoY") or "").strip():
        return "unlocated", "none", 0, False

    def matches_coordinates(entry):
        return matching_coordinates(row, entry)

    pin = find_override(manual_pins, auth, comm, stop, row.get("route") or row.get("Route", ""))
    pin_conflict = isinstance(pin, dict) and not matches_coordinates(pin)
    if matches_coordinates(pin):
        return pin['accuracy'], "manual_verified", pin['estimated_radius_m'], True

    ref_entry = matching_reference(row, ref_stops, full_k) if ref_stops else None
    if (matches_coordinates(ref_entry) and ref_entry.get("source") == "council_gis"
            and ref_entry.get("source_url")):
        return "exact", "council_gis", 10, False

    ref_src = (ref_entry.get("source", "")
               if matches_coordinates(ref_entry) and ref_entry.get("source_url") else "")
    community_radius = None
    if ref_src in ("osm_settlement", "osm_area", "community_reference", "council_map_estimate", "place_api"):
        community_radius = ref_entry.get("estimated_radius_m", 1000)
        if not isinstance(community_radius, int) or isinstance(community_radius, bool) or community_radius < 1000:
            raise ValueError(f"Invalid community location radius for {full_k}: {community_radius!r}")

    # Many different stops at one point means the point is a fallback (e.g. a town or office postcode)
    if shared_points:
        x = (row.get("geox") or row.get("GeoX") or "").strip()
        y = (row.get("geoy") or row.get("GeoY") or "").strip()
        shared = shared_points.get((auth, x, y))
        if shared:
            return "community", "shared_fallback_point", max(
                10000 if shared[1] > 1 else 2000, community_radius or 0
            ), False

    # A "postcode centroid" must be near its postcode; otherwise the coordinate came from elsewhere
    postcode_mismatch_m = None
    if pc_centroids and pc in pc_centroids:
        try:
            x = float(row.get("geox") or row.get("GeoX") or "")
            y = float(row.get("geoy") or row.get("GeoY") or "")
            d = haversine_m(x, y, pc_centroids[pc][0], pc_centroids[pc][1])
            if d > POSTCODE_MISMATCH_M:
                postcode_mismatch_m = d
        except ValueError:
            pass

    poi_keywords = (
        "hall", "school", "church", "chapel", "pub", "inn", "arms", "tavern",
        "library", "centre", "center", "car park", "surgery", "clinic", "health",
        "nursery", "club", "pavilion", "station", "post office", "shop",
        "stores", "supermarket", "hotel", "care home", "college", "academy",
        "memorial", "playing field", "recreation ground", "institute",
        "reading room", "almshouses", "methodist", "baptist", "museum",
    )
    vague_prefixes = (
        "opp ", "opp.", "opposite", "near ", "adj ", "adj.", "adjacent",
        "outside ", "layby", "gate", "footpath", "corner", "junction",
    )
    stop_l = stop.lower().strip()
    is_poi = any(kw in stop_l for kw in poi_keywords) and not any(stop_l.startswith(vp) for vp in vague_prefixes)

    def postcode_result():
        if postcode_mismatch_m:
            return "community", "settlement_centroid", max(1000, round(postcode_mismatch_m)), False
        return "postcode", "postcode_centroid", 200, False

    if ref_src in ("osm_search", "nominatim"):
        if ref_entry.get("accuracy") in ("community", "settlement", "area"):
            return "community", "osm_settlement", max(1000, community_radius or 0), False
        if ref_entry.get("accuracy") == "street":
            return "street", "osm_street_approx", 300, False
        if ref_entry.get("accuracy") == "landmark" and ref_entry.get("source_url"):
            return "landmark", "osm_poi", 35, False
        if is_poi:
            return "landmark", "osm_poi", 35, False
        return "street", "osm_street_approx", 300, False

    if ref_src == "place_api":
        return "community", "settlement_centroid", community_radius, False

    if community_radius is not None:
        return "community", ref_src, community_radius, False

    if ref_src == "postcode_api":
        return postcode_result()

    if ref_src == "highland_gazetteer":
        if is_poi:
            return "landmark", "gazetteer_poi", 35, False
        if pc:
            return postcode_result()
        return "community", "settlement_centroid", 1000, False

    if pin_conflict or (isinstance(ref_entry, dict) and not matches_coordinates(ref_entry)):
        distances = []
        for entry in (pin, ref_entry):
            if isinstance(entry, dict) and not matches_coordinates(entry):
                try:
                    distances.append(haversine_m(
                        float(row.get("geox") or row.get("GeoX")),
                        float(row.get("geoy") or row.get("GeoY")),
                        float(entry["geox"]), float(entry["geoy"])))
                except (KeyError, TypeError, ValueError):
                    pass
        return "community", "unverified_coordinates", max(1000, round(max(distances, default=0))), False

    return "community", "source_review_pending", 1000, False


def sync_library_services_reference():
    """Generates data/library-services.csv lookup from services.csv to satisfy schema foreignKeys."""
    if not SERVICES_CSV.exists():
        return
    rows = []
    with open(SERVICES_CSV, mode='r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for r in reader:
            code = r.get('local_authority_code')
            name = r.get('official_name') or r.get('local_authority')
            if code:
                rows.append({'local_authority_code': code, 'local_authority': name})
    with open(REF_SERVICES_CSV, mode='w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['local_authority_code', 'local_authority'], lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def combine_datasets():
    """Combines all authority CSV files in data/ into unified CSV and GeoJSON datasets."""
    sync_library_services_reference()

    csv_files = sorted([
        f for f in DATA_DIR.glob('*.csv')
        if not f.name.startswith('uk_')
        and f.name != 'library-services.csv'
        and not f.stem.endswith('_routes')
        and 'review_queue' not in f.name
    ])

    print(f"Combining {len(csv_files)} local authority datasets...")

    manual_pins = load_overrides(MANUAL_PINS_FILE)
    unmatched_overrides = set(manual_pins)
    ref_stops = load_json_dict(STOPS_REF_FILE)
    postcode_radii = load_json_dict(POSTCODE_RADII_FILE)
    pc_centroids = load_json_dict(POSTCODE_CENTROIDS_FILE)
    gis_verified = set()
    if GIS_VERIFIED_FILE.exists():
        gis_verified = set(json.loads(GIS_VERIFIED_FILE.read_text(encoding='utf-8')))
    shared_rows = []
    for file_path in csv_files:
        with open(file_path, mode='r', encoding='utf-8') as f:
            shared_rows.extend(sanitize_row(r) for r in csv.DictReader(f))
    shared_points = find_shared_points(shared_rows)
    all_rows = []
    accuracy_rows = []
    fieldnames = None
    geocoded_count = 0
    non_geocoded_count = 0
    features = []

    for file_path in csv_files:
        with open(file_path, mode='r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            if fieldnames is None:
                fieldnames = reader.fieldnames
            elif reader.fieldnames != fieldnames:
                print(f"Warning: Header mismatch in {file_path.name}")

            for row in reader:
                row = sanitize_row(row)
                require_applied(row, manual_pins)
                auth_val = row.get("local_authority") or row.get("Local authority", "")
                comm_val = row.get("community") or row.get("Community", "")
                stop_val = row.get("stop") or row.get("Stop", "")
                route_val = row.get("route") or row.get("Route", "")
                unmatched_overrides.discard(stop_key(auth_val, comm_val, stop_val))
                if route_val:
                    unmatched_overrides.discard(stop_key(auth_val, comm_val, stop_val, route_val))
                all_rows.append(row)

                tier, source, radius_m, verified = determine_accuracy(row, manual_pins, ref_stops, gis_verified, shared_points, pc_centroids)
                source_method, source_reference = coordinate_provenance(row, manual_pins, ref_stops)
                if source == 'postcode_centroid':
                    pc_clean = (row.get('postcode') or row.get('Postcode') or '').strip().upper()
                    if pc_clean in postcode_radii:
                        radius_m = postcode_radii[pc_clean]
                accuracy_rows.append({
                    'local_authority': row.get('local_authority') or row.get('Local authority', ''),
                    'local_authority_code': row.get('local_authority_code') or row.get('Local authority code', ''),
                    'mobile_name': row.get('mobile_name') or row.get('Mobile name', ''),
                    'route': row.get('route') or row.get('Route', ''),
                    'community': row.get('community') or row.get('Community', ''),
                    'stop': row.get('stop') or row.get('Stop', ''),
                    'address': row.get('address') or row.get('Address', ''),
                    'postcode': row.get('postcode') or row.get('Postcode', ''),
                    'geox': row.get('geox') or row.get('GeoX', ''),
                    'geoy': row.get('geoy') or row.get('GeoY', ''),
                    'accuracy_tier': tier,
                    'geocoding_source': source,
                    'coordinate_source': source_method,
                    'coordinate_source_reference': source_reference,
                    'estimated_radius_m': radius_m,
                    'verified': verified
                })

                # Build GeoJSON feature if coordinates are valid
                geox_str = (row.get('geox') or row.get('GeoX') or '').strip()
                geoy_str = (row.get('geoy') or row.get('GeoY') or '').strip()

                try:
                    if geox_str and geoy_str:
                        lon = round(float(geox_str), 5)
                        lat = round(float(geoy_str), 5)
                        if 'geox' in row:
                            row['geox'] = f"{lon:.5f}"
                            row['geoy'] = f"{lat:.5f}"
                        else:
                            row['GeoX'] = f"{lon:.5f}"
                            row['GeoY'] = f"{lat:.5f}"
                        # Basic UK bounds check (-9.0 to 2.5 lon, 49.0 to 61.5 lat)
                        if -9.0 <= lon <= 2.5 and 49.0 <= lat <= 61.5:
                            geocoded_count += 1
                            feature_props = {
                                k: v for k, v in row.items()
                                if k not in ('geox', 'geoy', 'GeoX', 'GeoY')
                            }
                            feature_props['accuracy_tier'] = tier
                            feature_props['geocoding_source'] = source
                            feature_props['coordinate_source'] = source_method
                            feature_props['coordinate_source_reference'] = source_reference
                            feature_props['estimated_radius_m'] = radius_m
                            feature_props['verified'] = verified

                            feature = {
                                "type": "Feature",
                                "geometry": {
                                    "type": "Point",
                                    "coordinates": [lon, lat]
                                },
                                "properties": feature_props
                            }
                            features.append(feature)
                        else:
                            non_geocoded_count += 1
                    else:
                        non_geocoded_count += 1
                except ValueError:
                    non_geocoded_count += 1

    if unmatched_overrides:
        raise ValueError(f"Reviewed overrides have no matching stop: {', '.join(sorted(unmatched_overrides))}")

    # 1. Write unified CSV
    with open(OUTPUT_CSV, mode='w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator='\n')
        writer.writeheader()
        writer.writerows(all_rows)

    print(f"Saved {len(all_rows)} stops to {OUTPUT_CSV.name}")

    # 2. Write unified GeoJSON
    geojson_data = {
        "type": "FeatureCollection",
        "name": "uk_mobile_library_stops",
        "features": features
    }

    with open(OUTPUT_GEOJSON, mode='w', encoding='utf-8') as f:
        json.dump(geojson_data, f, indent=2, ensure_ascii=False)

    print(f"Saved {len(features)} spatial features to {OUTPUT_GEOJSON.name}")
    print(f"Geocoded stops: {geocoded_count} | Ungeocoded stops: {non_geocoded_count}")

    # 3. Write companion accuracy dataset
    accuracy_fieldnames = [
        'local_authority', 'local_authority_code', 'mobile_name', 'route',
        'community', 'stop', 'address', 'postcode', 'geox', 'geoy',
        'accuracy_tier', 'geocoding_source', 'coordinate_source', 'coordinate_source_reference',
        'estimated_radius_m', 'verified'
    ]
    with open(OUTPUT_ACCURACY_CSV, mode='w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=accuracy_fieldnames, lineterminator='\n')
        writer.writeheader()
        writer.writerows(accuracy_rows)

    print(f"Saved {len(accuracy_rows)} accuracy records to {OUTPUT_ACCURACY_CSV.name}")

    # 4. Combine routes and run checks before producing the summary.
    from routing import combine_routes
    import audit_plausibility
    from generate_briefing import generate_briefing

    combine_routes()
    plausibility_flags = audit_plausibility.run()

    # 5. Validate before publishing the summary and briefing.
    try:
        from frictionless import Resource, Schema
        schema = Schema(str(SCHEMA_PATH))
        schema.foreign_keys = []
        res = Resource(str(OUTPUT_CSV.name), basepath=str(DATA_DIR), schema=schema)
        rep = res.validate()
        if rep.valid:
            print("Unified dataset passed Frictionless Table Schema validation! (valid=True)")
        else:
            errors = rep.flatten(['rowNumber', 'fieldName', 'message'])[:5]
            raise ValueError(f"Unified dataset failed schema validation: {errors}")
    except ImportError:
        raise ImportError("Frictionless is required to validate the combined dataset") from None
    generate_summary(all_rows, accuracy_rows, plausibility_flags)
    generate_briefing()


def count_route_omissions(path):
    """Count omitted route groups separately from flags on published legs."""
    counts = {'total': 0, 'missing_coordinates': 0, 'travel_time': 0, 'other': 0}
    with path.open(encoding='utf-8', newline='') as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or 'reason' not in reader.fieldnames:
            raise ValueError(f"Missing route omission reasons in {path}")
        for row in reader:
            reason = (row.get('reason') or '').strip()
            if not reason:
                raise ValueError(f"Empty route omission reason in {path}")
            counts['total'] += 1
            if reason == 'At least one stop has no coordinates.':
                counts['missing_coordinates'] += 1
            elif reason.startswith('Estimated travel from '):
                counts['travel_time'] += 1
            else:
                counts['other'] += 1
    return counts


def count_partial_route_groups(path):
    features = json.loads(path.read_text(encoding='utf-8'))['features']
    return len({
        (f['properties']['local_authority'], f['properties']['local_authority_code'],
         f['properties']['mobile'], f['properties']['route'])
        for f in features if f['properties'].get('route_status') == 'partial'
    })


def generate_summary(all_rows, accuracy_rows, plausibility_flags=None):
    """Calculates nationwide service metrics and saves data/summary.json."""
    from collections import Counter, defaultdict
    from datetime import datetime, timezone
    import statistics

    # 1. Authority mappings
    services_map = {}
    if SERVICES_CSV.exists():
        with open(SERVICES_CSV, mode='r', encoding='utf-8') as f:
            for r in csv.DictReader(f):
                if r.get('dataset_slug'):
                    services_map[r['dataset_slug']] = r
                    services_map[r['local_authority']] = r

    # 2. Stops and accuracy metrics
    authorities = set()
    vehicles = set()
    routes = set()
    auth_stops = defaultdict(list)
    for r in all_rows:
        auth = r.get('local_authority') or r.get('Local authority', '')
        mob = r.get('mobile_name') or r.get('Mobile name', '')
        rt = r.get('route') or r.get('Route', '')
        authorities.add(auth)
        vehicles.add((auth, mob))
        routes.add((auth, mob, rt))
        auth_stops[auth].append(r)

    total_acc = Counter()
    auth_acc = defaultdict(Counter)
    for r in accuracy_rows:
        auth = r.get('local_authority') or r.get('Local authority', '')
        tier = r.get('accuracy_tier') or r.get('Accuracy tier', '')
        total_acc[tier] += 1
        auth_acc[auth][tier] += 1

    total_stops = len(all_rows)
    distinct_stop_locations = len({
        (
            r.get('local_authority') or r.get('Local authority', ''),
            (r.get('community') or r.get('Community', '')).strip().lower(),
            (r.get('stop') or r.get('Stop', '')).strip().lower(),
        )
        for r in all_rows
    })

    # 3. Route & travel metrics
    auth_routes = defaultdict(lambda: {'trips': 0, 'dist': 0.0, 'dur': 0.0})
    total_trips = 0
    total_dist_m = 0.0
    total_dur_s = 0.0
    long_legs = 0
    long_leg_dist_m = 0.0

    if ROUTES_CSV.exists():
        with open(ROUTES_CSV, mode='r', encoding='utf-8') as f:
            for r in csv.DictReader(f):
                auth = r.get('local_authority', '')
                d = float(r.get('distance', 0) or 0)
                t = float(r.get('duration', 0) or 0)
                total_trips += 1
                total_dist_m += d
                total_dur_s += t
                if d > LONG_LEG_M:
                    long_legs += 1
                    long_leg_dist_m += d
                auth_routes[auth]['trips'] += 1
                auth_routes[auth]['dist'] += d
                auth_routes[auth]['dur'] += t

    total_dist_km = round(total_dist_m / 1000.0, 1)
    total_dist_mi = round(total_dist_km * 0.621371, 1)
    total_dur_hrs = round(total_dur_s / 3600.0, 1)
    avg_leg_dist_km = round((total_dist_km / total_trips), 2) if total_trips else 0.0
    avg_leg_dist_mi = round((avg_leg_dist_km * 0.621371), 2) if total_trips else 0.0
    avg_leg_dur_min = round((total_dur_s / total_trips) / 60.0, 1) if total_trips else 0.0

    exact_c = total_acc.get('exact', 0)
    landmark_c = total_acc.get('landmark', 0)
    postcode_c = total_acc.get('postcode', 0)
    street_c = total_acc.get('street', 0)
    community_c = total_acc.get('community', 0)
    unlocated_c = total_acc.get('unlocated', 0)
    high_conf_c = exact_c + landmark_c
    mod_conf_c = postcode_c
    low_conf_c = street_c + community_c

    # Service coverage and confidence summary from services.csv
    service_status_counts = Counter()
    service_confidence_counts = Counter()
    if SERVICES_CSV.exists():
        with open(SERVICES_CSV, mode='r', encoding='utf-8') as f:
            for r in csv.DictReader(f):
                st = r.get('status', '')
                if st and st != 'Dissolved Historic Council':
                    service_status_counts[st] += 1
                    conf = r.get('confidence', 'High')
                    service_confidence_counts[conf] += 1

    # 4. Per-authority list
    authorities_list = []
    for auth in sorted(authorities):
        s_rows = auth_stops[auth]
        auth_code = (s_rows[0].get('local_authority_code') or s_rows[0].get('Local authority code', '')) if s_rows else ''
        auth_slug = ''
        if auth in services_map:
            auth_slug = services_map[auth].get('dataset_slug', '')
        elif auth_code:
            for s_info in services_map.values():
                if s_info.get('local_authority_code') == auth_code:
                    auth_slug = s_info.get('dataset_slug', '')
                    break

        auth_v = {r.get('mobile_name') or r.get('Mobile name', '') for r in s_rows}
        auth_r = {(r.get('mobile_name') or r.get('Mobile name', ''), r.get('route') or r.get('Route', '')) for r in s_rows}
        auth_distinct_stops = {
            (
                (r.get('community') or r.get('Community', '')).strip().lower(),
                (r.get('stop') or r.get('Stop', '')).strip().lower(),
            )
            for r in s_rows
        }
        r_info = auth_routes[auth]
        a_acc = auth_acc[auth]

        authorities_list.append({
            'local_authority': auth,
            'local_authority_code': auth_code,
            'dataset_slug': auth_slug,
            'vehicles': len(auth_v),
            'routes': len(auth_r),
            'stops': len(s_rows),
            'distinct_stop_locations': len(auth_distinct_stops),
            'trips': r_info['trips'],
            'distance_km': round(r_info['dist'] / 1000.0, 1),
            'distance_miles': round((r_info['dist'] / 1000.0) * 0.621371, 1),
            'duration_hours': round(r_info['dur'] / 3600.0, 1),
            'accuracy': {
                'exact': a_acc.get('exact', 0),
                'landmark': a_acc.get('landmark', 0),
                'postcode': a_acc.get('postcode', 0),
                'street': a_acc.get('street', 0),
                'community': a_acc.get('community', 0),
                'unlocated': a_acc.get('unlocated', 0)
            }
        })

    # Nation-level accuracy aggregation
    code_to_nation = {}
    if SERVICES_CSV.exists():
        with open(SERVICES_CSV, mode='r', encoding='utf-8') as f:
            for r in csv.DictReader(f):
                if r.get('local_authority_code') and r.get('status') != 'Dissolved Historic Council':
                    code_to_nation[r['local_authority_code']] = r.get('nation', '')

    nat_acc = defaultdict(Counter)
    for a in authorities_list:
        nat = code_to_nation.get(a['local_authority_code'], 'Unknown')
        nat_acc[nat]['stops'] += a['stops']
        for tk, tv in a['accuracy'].items():
            nat_acc[nat][tk] += tv

    acc_by_nation = {}
    for nat in ('England', 'Scotland', 'Wales', 'Northern Ireland'):
        d = nat_acc[nat]
        t = d['stops']
        hi = d['exact'] + d['landmark']
        mod = d['postcode']
        lo = d['street'] + d['community']
        acc_by_nation[nat] = {
            'stops': t,
            'exact': {'count': d['exact'], 'percentage': round(d['exact'] / t * 100, 1) if t else 0},
            'landmark': {'count': d['landmark'], 'percentage': round(d['landmark'] / t * 100, 1) if t else 0},
            'postcode': {'count': mod, 'percentage': round(mod / t * 100, 1) if t else 0},
            'street': {'count': d['street'], 'percentage': round(d['street'] / t * 100, 1) if t else 0},
            'community': {'count': d['community'], 'percentage': round(d['community'] / t * 100, 1) if t else 0},
            'unlocated': {'count': d['unlocated'], 'percentage': round(d['unlocated'] / t * 100, 1) if t else 0},
            'high_confidence_total': {'count': hi, 'percentage': round(hi / t * 100, 1) if t else 0},
            'moderate_confidence_total': {'count': mod, 'percentage': round(mod / t * 100, 1) if t else 0},
            'low_confidence_total': {'count': lo, 'percentage': round(lo / t * 100, 1) if t else 0},
        }

    # Nation-level plausibility aggregation
    auth_to_nation = {}
    if SERVICES_CSV.exists():
        with open(SERVICES_CSV, mode='r', encoding='utf-8') as f:
            for r in csv.DictReader(f):
                if r.get('local_authority') and r.get('status') != 'Dissolved Historic Council':
                    auth_to_nation[r['local_authority']] = r.get('nation', '')

    plaus_by_nat = defaultdict(Counter)
    for pf in (plausibility_flags or []):
        pnat = auth_to_nation.get(pf.get('local_authority', ''), 'Unknown')
        plaus_by_nat[pnat]['total_flags'] += 1
        plaus_by_nat[pnat][pf.get('check_type', '')] += 1
        if pf.get('accuracy_tier') in ('postcode', 'street', 'community'):
            plaus_by_nat[pnat]['non_exact_flagged'] += 1

    plaus_nation_summary = {
        nat: {
            'total_flags': plaus_by_nat[nat]['total_flags'],
            'travel_time_mismatch': plaus_by_nat[nat]['travel_time_mismatch'],
            'route_detour_reversal': plaus_by_nat[nat]['route_detour_reversal'],
            'postcode_coordinate_mismatch': plaus_by_nat[nat]['postcode_coordinate_mismatch'],
            'long_leg': plaus_by_nat[nat]['long_leg'],
            'non_exact_flagged': plaus_by_nat[nat]['non_exact_flagged'],
        }
        for nat in ('England', 'Scotland', 'Wales', 'Northern Ireland')
    }

    summary_data = {
        'generated_at': datetime.now(timezone.utc).isoformat(),
        'coordinate_sources': dict(sorted(Counter(r['coordinate_source'] for r in accuracy_rows).items())),
        'national_totals': {
            'authorities_with_mobile_service': len(authorities),
            'active_vehicles': len(vehicles),
            'routes': len(routes),
            'stops': total_stops,
            'distinct_stop_locations': distinct_stop_locations,
            'trips': total_trips,
            'distance_km': total_dist_km,
            'distance_miles': total_dist_mi,
            'duration_hours': total_dur_hrs,
            'legs_over_50km': long_legs,
            'distance_km_in_legs_over_50km': round(long_leg_dist_m / 1000.0, 1),
            'average_trip_distance_km': avg_leg_dist_km,
            'average_trip_distance_miles': avg_leg_dist_mi,
            'average_trip_duration_minutes': avg_leg_dur_min
        },
        'service_coverage': {
            'total_active_library_authorities': sum(service_status_counts.values()),
            'by_status': dict(service_status_counts),
            'by_confidence': dict(service_confidence_counts)
        },
        'coordinate_accuracy': {
            'exact': {'count': exact_c, 'percentage': round(exact_c / total_stops * 100, 1) if total_stops else 0},
            'landmark': {'count': landmark_c, 'percentage': round(landmark_c / total_stops * 100, 1) if total_stops else 0},
            'postcode': {'count': postcode_c, 'percentage': round(postcode_c / total_stops * 100, 1) if total_stops else 0},
            'street': {'count': street_c, 'percentage': round(street_c / total_stops * 100, 1) if total_stops else 0},
            'community': {'count': community_c, 'percentage': round(community_c / total_stops * 100, 1) if total_stops else 0},
            'unlocated': {'count': unlocated_c, 'percentage': round(unlocated_c / total_stops * 100, 1) if total_stops else 0},
            'high_confidence_total': {'count': high_conf_c, 'percentage': round(high_conf_c / total_stops * 100, 1) if total_stops else 0},
            'moderate_confidence_total': {'count': mod_conf_c, 'percentage': round(mod_conf_c / total_stops * 100, 1) if total_stops else 0},
            'low_confidence_total': {'count': low_conf_c, 'percentage': round(low_conf_c / total_stops * 100, 1) if total_stops else 0},
            'postcode_radius_stats_m': (lambda rs: {
                'median': round(statistics.median(rs)) if rs else 200,
                'min': min(rs) if rs else 200,
                'max': max(rs) if rs else 200,
            })([int(r.get('estimated_radius_m', 200)) for r in accuracy_rows if r.get('geocoding_source') == 'postcode_centroid']),
            'by_nation': acc_by_nation,
        },
        'plausibility_audit': {
            'total_flags': len(plausibility_flags or []),
            'travel_time_mismatch': sum(1 for x in (plausibility_flags or []) if x.get('check_type') == 'travel_time_mismatch'),
            'route_detour_reversal': sum(1 for x in (plausibility_flags or []) if x.get('check_type') == 'route_detour_reversal'),
            'postcode_coordinate_mismatch': sum(1 for x in (plausibility_flags or []) if x.get('check_type') == 'postcode_coordinate_mismatch'),
            'long_leg': sum(1 for x in (plausibility_flags or []) if x.get('check_type') == 'long_leg'),
            'non_exact_flagged': sum(1 for x in (plausibility_flags or []) if x.get('accuracy_tier') in ('postcode', 'street', 'community')),
            'by_nation': plaus_nation_summary,
        },
        'route_omissions': count_route_omissions(ROUTE_OMISSIONS_CSV),
        'partial_route_groups': count_partial_route_groups(ROUTES_GEOJSON),
        'authorities': authorities_list
    }

    # Preserve generated_at if summary contents (excluding timestamp) are unchanged
    if SUMMARY_JSON.exists():
        try:
            existing = json.loads(SUMMARY_JSON.read_text(encoding='utf-8'))
            if {k: v for k, v in existing.items() if k != 'generated_at'} == {k: v for k, v in summary_data.items() if k != 'generated_at'}:
                summary_data['generated_at'] = existing.get('generated_at', summary_data['generated_at'])
        except Exception:
            pass

    with open(SUMMARY_JSON, mode='w', encoding='utf-8', newline='\n') as f:
        json.dump(summary_data, f, indent=2)

    print(f"✓ Saved national statistics summary to {SUMMARY_JSON.name}")


if __name__ == '__main__':
    combine_datasets()
