"""
Dedicated Lancashire Mobile Library Extractor.
Extracts all 498 official pre-geocoded mobile library stops from Lancashire County
Council's live ArcGIS FeatureServer in WGS84 coordinates, maps them to
schema-librarydata/mobile-library-stops.json, and writes data/lancashire.csv.
"""

import json
import csv
import re
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from _common import create_mobile_library_file
from geocoder import Geocoder, normalise_key

ARCGIS_URL = (
    "https://services-eu1.arcgis.com/9MmxkLJT84uEwsJx/arcgis/rest/services/"
    "Mobile_Library_Timetables/FeatureServer/1/query?"
    "where=1%3D1&outFields=*&returnGeometry=true&outSR=4326&f=json"
)
ARCGIS_ROUTES_URL = (
    "https://services-eu1.arcgis.com/9MmxkLJT84uEwsJx/arcgis/rest/services/"
    "MobileLibraryRoutePath/FeatureServer/1/query?"
    "where=1%3D1&outFields=*&returnGeometry=true&outSR=4326&f=json"
)
RAW_DIR = Path(__file__).resolve().parent.parent / 'raw' / 'lancashire'
OFFICIAL_ROUTES_DIR = Path(__file__).resolve().parent.parent / 'data' / 'routes' / 'official'
LOCAL_AUTHORITY = 'Lancashire'
LOCAL_AUTHORITY_CODE = 'E10000017'
TIMETABLE_URL = 'https://www.lancashire.gov.uk/libraries/mobile-library/'
DASHBOARD_URL = 'https://lancashirecounty.maps.arcgis.com/apps/dashboards/4da172b047eb4300bd30fc77d974779e'
WEB_MAP_URL = 'https://lancashirecounty.maps.arcgis.com/sharing/rest/content/items/ebb5c7d628bc47e59dcae6616c5f3347/data?f=json'


def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "MobileLibrariesBot/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode('utf-8'))


def archive_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding='utf-8')


def check_web_map(data):
    """Require the council map's published three-week and suspension rules."""
    layers = [layer for layer in data.get('operationalLayers', [])
              if layer.get('title') == 'Mobile Library Timetables']
    if len(layers) != 1:
        raise ValueError('Lancashire council map timetable layer is missing or ambiguous')
    layer = layers[0]
    expression = next((entry.get('expression', '') for entry in layer.get('popupInfo', {}).get('expressionInfos', [])
                       if entry.get('name') == 'expr0'), '')
    definition = layer.get('layerDefinition', {}).get('definitionExpression', '')
    compact = re.sub(r'\s+', '', expression)
    if (not re.search(r'var\s+freq\s*=\s*21\b', expression)
            or "varknownVisit=DateAdd($feature.KnownVisit,-freq,'days')" not in compact
            or 'days=freq-(dd%freq)' not in compact or 'if($feature.Suspended==0)' not in compact
            or "HomeLibraryService = '' OR HomeLibraryService IS NULL" != definition):
        raise ValueError('Lancashire council map recurrence or inclusion rules changed; review the source')


def fetch_web_map():
    path = RAW_DIR / date.today().isoformat() / 'web_map.json'
    data = json.loads(path.read_text(encoding='utf-8')) if path.exists() else fetch_json(WEB_MAP_URL)
    check_web_map(data)
    if not path.exists():
        archive_json(path, data)
    return data


def fetch_arcgis_data():
    """Fetch live features from Lancashire ArcGIS FeatureServer, saving a dated raw copy for offline reproducibility."""
    today = date.today().isoformat()
    out_dir = RAW_DIR / today
    out_file = out_dir / 'arcgis_features.json'
    count_file = out_dir / 'arcgis_count.json'
    count = (json.loads(count_file.read_text(encoding='utf-8')) if count_file.exists()
             else fetch_json(ARCGIS_URL.split('?', 1)[0] + '?where=1%3D1&returnCountOnly=true&f=json'))
    data = json.loads(out_file.read_text(encoding='utf-8')) if out_file.exists() else fetch_json(ARCGIS_URL)
    features = data.get('features')
    expected = count.get('count')
    if (not isinstance(expected, int) or isinstance(expected, bool) or expected <= 0
            or not isinstance(features, list) or len(features) != expected
            or data.get('exceededTransferLimit')):
        raise ValueError(f'Lancashire feature response is incomplete; expected {expected}')
    ids = [(feature.get('attributes') or {}).get('OBJECTID') for feature in features]
    if None in ids or len(set(ids)) != expected:
        raise ValueError('Lancashire feature IDs are missing or duplicated')
    if not count_file.exists():
        archive_json(count_file, count)
    if not out_file.exists():
        archive_json(out_file, data)
    return data


def fetch_official_routes():
    """Fetch official Lancashire route paths layer and save as standard GeoJSON in data/routes/official/."""
    today = datetime.now().strftime("%Y-%m-%d")
    out_dir = RAW_DIR / today
    raw_file = out_dir / 'official_routes.json'
    OFFICIAL_ROUTES_DIR.mkdir(parents=True, exist_ok=True)
    out_geojson = OFFICIAL_ROUTES_DIR / 'lancashire_official_routes.geojson'

    try:
        print("Fetching official route paths from Lancashire ArcGIS FeatureServer...")
        req = urllib.request.Request(ARCGIS_ROUTES_URL, headers={"User-Agent": "MobileLibrariesBot/1.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            content = resp.read().decode('utf-8')
            out_dir.mkdir(parents=True, exist_ok=True)
            raw_file.write_text(content, encoding='utf-8')
            data = json.loads(content)
    except Exception as e:
        print(f"Warning: Failed to fetch official routes ({e}), checking cache...")
        if raw_file.exists():
            data = json.loads(raw_file.read_text(encoding='utf-8'))
        else:
            return None

    day_map = {1: 'Monday', 2: 'Tuesday', 3: 'Wednesday', 4: 'Thursday', 5: 'Friday', 6: 'Saturday', 7: 'Sunday'}
    features = []
    for f in data.get('features', []):
        attrs = f.get('attributes', {})
        geom = f.get('geometry', {})
        paths = geom.get('paths', [])
        if not paths:
            continue

        obj_id = attrs.get('OBJECTID')
        mob = attrs.get('Mobile', '')
        base = attrs.get('BaseLibrary', '')
        route_num = attrs.get('Route', 1)
        day = attrs.get('WeekDay') or ''

        # Map day number or text format
        if not day and attrs.get('DayOfWeekTXT'):
            txt = str(attrs.get('DayOfWeekTXT')).strip()
            if txt.isdigit():
                day = day_map.get(int(txt), '')
            elif '-' in txt:
                day = txt.split('-')[-1].strip()
            else:
                day = txt

        # Handle unlabelled Route 31 feature in official layer
        if not mob and obj_id == 74:
            mob = 'ML3'
            base = 'Garstang'
            route_num = 31
            day = 'Wednesday'

        mob_name = f"{mob} ({base})" if base else mob
        route_name = f"Route {route_num} - {day}" if day else f"Route {route_num}"

        # Standardise to GeoJSON LineString (or MultiLineString)
        if len(paths) == 1:
            geo = {"type": "LineString", "coordinates": paths[0]}
        else:
            geo = {"type": "MultiLineString", "coordinates": paths}

        features.append({
            "type": "Feature",
            "geometry": geo,
            "properties": {
                "mobile": mob_name,
                "route": route_name,
                "district": attrs.get('District', ''),
                "base_library": base,
                "length_m": attrs.get('Shape__Length', 0),
                "source": "official",
                "authority": "Lancashire",
                "authority_code": LOCAL_AUTHORITY_CODE
            }
        })

    geojson_doc = {
        "type": "FeatureCollection",
        "features": features
    }
    out_geojson.write_text(json.dumps(geojson_doc, indent=2), encoding='utf-8')
    print(f"Saved {len(features)} official route polylines to {out_geojson.name}")
    return geojson_doc


def format_time_num(val):
    """Format a council HHMM time without inventing a missing time."""
    if val is None or val == '':
        raise ValueError('Lancashire source has a missing time')
    val_str = str(val).zfill(4)
    if not re.fullmatch(r'\d{4}', val_str):
        raise ValueError(f'Invalid Lancashire time {val!r}')
    return datetime.strptime(val_str, '%H%M').strftime('%H:%M')


def stop_name_for(attrs):
    details = attrs.get('StopDetails') or ''
    return attrs.get('Roadname') or (details.split(':', 1)[-1].strip() if details else '')


def parse_features(features, geocoder, today, issues):
    """Retain active public map features using the council's published three-week formula."""
    selected = []
    for feature in features:
        attrs = feature.get('attributes') or {}
        suspended = attrs.get('Suspended')
        if suspended not in (0, 1):
            raise ValueError(f"Lancashire feature {attrs.get('OBJECTID')} has unknown suspension status")
        if suspended:
            issues.append(f"Feature {attrs.get('OBJECTID')}: council map marks this stop temporarily suspended")
            continue
        if attrs.get('HomeLibraryService'):
            issues.append(f"Feature {attrs.get('OBJECTID')}: excluded by council map home-library filter")
            continue
        selected.append(feature)

    point_groups = {}
    for feature in selected:
        attrs = feature['attributes']
        community = attrs.get('Locality') or attrs.get('District') or 'Lancashire'
        stop = stop_name_for(attrs)
        if not stop:
            raise ValueError(f"Lancashire feature {attrs.get('OBJECTID')} has no stop name")
        geometry = feature.get('geometry') or {}
        if geometry.get('x') is not None and geometry.get('y') is not None:
            key = (normalise_key(community), normalise_key(stop))
            point_groups.setdefault(key, set()).add((round(float(geometry['x']), 5),
                                                     round(float(geometry['y']), 5)))
    ambiguous = {key for key, points in point_groups.items() if len(points) > 1}
    seen_ambiguous = {}
    stops = []
    for feature in selected:
        attrs = feature['attributes']
        geom = feature.get('geometry') or {}
        lon, lat = geom.get('x'), geom.get('y')
        mobile_code = attrs.get('Mobile') or 'Mobile'
        base_lib = attrs.get('BaseLibrary') or ''
        mobile_name = f"{mobile_code} ({base_lib})" if base_lib else mobile_code
        route_num = attrs.get('Route')
        if route_num is None:
            raise ValueError(f"Lancashire feature {attrs.get('OBJECTID')} has no route")
        day = attrs.get('WeekDay') or (attrs.get('DayOfWeekTXT') or '').split('-')[-1].strip()
        if day not in ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'):
            raise ValueError(f"Lancashire feature {attrs.get('OBJECTID')} has invalid weekday {day!r}")
        route_name = f"Route {route_num} - {day}"
        district = attrs.get('District') or ''
        community = attrs.get('Locality') or district or 'Lancashire'
        stop_name = stop_name_for(attrs)
        arr_num, dep_num = attrs.get('VisitStartTime'), attrs.get('VisitEndTime')
        if arr_num is None or dep_num is None:
            match = re.fullmatch(r'\s*(\d{3,4})\s*-\s*(\d{3,4})\s*', attrs.get('Time_Range') or '')
            if not match:
                raise ValueError(f"Lancashire feature {attrs.get('OBJECTID')} has no readable time range")
            arr_num, dep_num = match.groups()
        arr, dep = format_time_num(arr_num), format_time_num(dep_num)
        if dep <= arr:
            raise ValueError(f"Lancashire feature {attrs.get('OBJECTID')} has an invalid time range")
        known_ms = attrs.get('KnownVisit')
        if known_ms is None:
            raise ValueError(f"Lancashire feature {attrs.get('OBJECTID')} has no known visit date")
        known = datetime.fromtimestamp(known_ms / 1000, ZoneInfo('Europe/London')).date()
        if known.strftime('%A') != day:
            raise ValueError(f"Lancashire feature {attrs.get('OBJECTID')} has inconsistent visit weekday")
        steps = max(0, (today - known).days + 20) // 21
        start = known + timedelta(days=steps * 21)

        key = (normalise_key(community), normalise_key(stop_name))
        if key in ambiguous:
            original = stop_name
            details = (attrs.get('StopDetails') or '').split(':', 1)[-1].strip()
            stop_name = f'{details or stop_name} ({arr})'
            identity = (normalise_key(community), normalise_key(stop_name))
            point = (round(float(lon), 5), round(float(lat), 5)) if lon is not None and lat is not None else None
            if identity in seen_ambiguous and seen_ambiguous[identity] != point:
                raise ValueError(f"Lancashire feature {attrs.get('OBJECTID')} still has an ambiguous stop identity")
            seen_ambiguous[identity] = point
            issues.append(f"Feature {attrs.get('OBJECTID')}: {community} / {original} has distinct map points; "
                          "using council stop details and arrival time")

        postcode_hint = str(attrs.get('Hazards') or '').strip()
        postcode = postcode_hint if len(postcode_hint.split()) == 2 else ''
        address = f"{stop_name}, {community}, {district}, Lancashire".strip(', ')
        if lon is not None and lat is not None:
            geocoder.remember_stop(LOCAL_AUTHORITY, community, stop_name, lon, lat, postcode,
                                   'council_gis', ARCGIS_URL)
        location = geocoder.resolve(LOCAL_AUTHORITY, community, stop_name, postcode, address)
        stops.append({
            'Local authority': LOCAL_AUTHORITY, 'Local authority code': LOCAL_AUTHORITY_CODE,
            'Mobile name': mobile_name, 'Route': route_name, 'Community': community, 'Stop': stop_name,
            'Address': address, 'Postcode': location.get('postcode') or postcode,
            'GeoX': location.get('geox', ''), 'GeoY': location.get('geoy', ''), 'Day': day,
            'Type': 'Public', 'Arrival': arr, 'Departure': dep, 'Frequency': 'FREQ=WEEKLY;INTERVAL=3',
            'Start': start.isoformat(), 'End': '', 'Exceptions': '', 'Timetable': DASHBOARD_URL,
        })
    if not stops:
        raise ValueError('Lancashire map contains no active public stops')
    return stops


def run():
    """Refresh active Lancashire stops using the archived council map and its published recurrence."""
    fetch_web_map()
    data = fetch_arcgis_data()
    geocoder = Geocoder()
    issues = []
    stops = parse_features(data['features'], geocoder, date.today(), issues)
    issue_file = RAW_DIR / date.today().isoformat() / 'source_issues.csv'
    with issue_file.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(['source_issue'])
        writer.writerows((issue,) for issue in issues)
    geocoder.save_caches()
    print(f"Extracted {len(stops)} stops for Lancashire.")
    create_mobile_library_file('lancashire.csv', stops)


if __name__ == '__main__':
    run()
