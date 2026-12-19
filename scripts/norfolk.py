"""Ingest Norfolk's council stop layer and source-backed route visit dates."""

import argparse
import csv
import io
import json
import logging
import math
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urljoin

import pdfplumber
import requests
from bs4 import BeautifulSoup

from _common import create_mobile_library_file, sanitize_text, save_raw
from geocoder import Geocoder, normalise_key

AUTHORITY_NAME = 'Norfolk'
AUTHORITY_CODE = 'E10000020'
ARCGIS_LAYER_URL = 'https://maps.norfolk.gov.uk/arcgis/rest/services/layers_ext/where_i_live/MapServer/16/query'
RAW_DIR = Path('raw/norfolk')
TIMETABLE_URL = 'https://www.norfolk.gov.uk/mobilelibraries'
POSTCODE_RE = re.compile(r'^([A-Za-z][A-Ha-hJ-Yj-y]?[0-9][A-Za-z0-9]? ?[0-9][A-Za-z]{2}|[Gg][Ii][Rr] ?0[Aa]{2})$')
VEHICLE_MAP = {'CEN': 'Central Mobile Library', 'DER': 'Dereham Mobile Library',
               'EDE': 'East Dereham Mobile Library'}


def tidy_name(value):
    name = sanitize_text(value).title()
    name = re.sub(r"(?<=[A-Za-z])'S\b", "'s", name)
    return re.sub(r'\s*-$', '', name)


def discover_route_pdfs(html):
    """Find every route and its PDF in the council's published route table."""
    routes = {}
    for row in BeautifulSoup(html, 'html.parser').select('tr'):
        header = row.find('th')
        route = ' '.join(header.get_text(' ', strip=True).split()) if header else ''
        if not re.fullmatch(r'(CEN|DER|EDE) [1-5]\d{2}', route):
            continue
        links = [urljoin(TIMETABLE_URL, link['href']) for link in row.select('a[href]')
                 if '.pdf' in link['href'].lower()]
        if len(links) != 1 or route in routes:
            raise ValueError(f'Norfolk route {route} does not have one unique PDF')
        routes[route] = links[0]
    if not routes:
        raise ValueError('Norfolk route page contains no timetable PDFs')
    return routes


def source_postcode(value, route, stop):
    value = (value or '').strip()
    if value and not POSTCODE_RE.fullmatch(value):
        logging.warning('Norfolk %s / %s has an incomplete postcode: %s', route, stop, value)
        return ''
    return value


def parse_route_pdf(content, route, url, today):
    """Read stops and actual visit dates from a council route PDF."""
    stops, text_parts = [], []
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if not text:
                raise ValueError(f'{route}: unreadable timetable page: {url}')
            text_parts.append(text)
            for table in page.extract_tables():
                if not table:
                    continue
                header = [' '.join((cell or '').lower().split()) for cell in table[0]]
                if header[:5] != ['village', 'stop name', 'arrival time', 'departure time', 'postcode']:
                    continue
                for row in table[1:]:
                    cells = [' '.join((cell or '').split()) for cell in row[:5]]
                    if not any(cells):
                        continue
                    if len(cells) != 5 or not all(cells[:4]):
                        raise ValueError(f'{route}: incomplete timetable stop: {cells}')
                    for index in (2, 3):
                        value = re.sub(r'\s+', '', cells[index])
                        try:
                            cells[index] = datetime.strptime(value, '%H:%M').strftime('%H:%M')
                        except ValueError as exc:
                            raise ValueError(f'{route}: invalid timetable time: {cells[index]!r}') from exc
                    stops.append(cells)
    text = '\n'.join(text_parts)
    match = re.search(r'Route Number:\s*((?:CEN|DER|EDE)\s*[1-5]\d{2})', text, re.IGNORECASE)
    if not match or normalise_key(match.group(1)) != normalise_key(route):
        raise ValueError(f'{route}: PDF route identity does not match {url}')
    _, marker, dates_text = text.partition('Upcoming Dates')
    if not marker or not stops:
        raise ValueError(f'{route}: PDF has no stop table or upcoming dates: {url}')
    found = re.findall(r'\b\d{1,2}\s+[A-Za-z]+\s+20\d{2}\b', dates_text)
    try:
        visits = sorted({datetime.strptime(value, '%d %B %Y').date() for value in found})
    except ValueError as exc:
        raise ValueError(f'{route}: invalid listed visit date in {url}') from exc
    if not visits or visits[-1] < today:
        raise ValueError(f'{route}: no current or future listed visits: {url}')
    return {'source_url': url, 'visits': visits, 'stops': stops}


def fetch_timetables(raw_dir, today):
    page = requests.get(TIMETABLE_URL, timeout=30)
    page.raise_for_status()
    routes = discover_route_pdfs(page.content)
    raw_dir.mkdir(parents=True, exist_ok=True)
    result = {}
    for route, url in routes.items():
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        parsed = parse_route_pdf(response.content, route, url, today)
        target = raw_dir / f'{route.replace(" ", "")}.pdf'
        if target.exists() and target.read_bytes() != response.content:
            raise ValueError(f'Norfolk source changed since it was archived: {target}')
        target.write_bytes(response.content)
        result[route] = parsed
    (raw_dir / 'timetable_sources.json').write_text(json.dumps(routes, indent=2) + '\n', encoding='utf-8')
    return result


def load_timetables(raw_dir, today):
    """Read an explicitly selected archive and its original council URLs."""
    manifest = json.loads((raw_dir / 'timetable_sources.json').read_text(encoding='utf-8'))
    if not isinstance(manifest, dict) or not manifest:
        raise ValueError(f'No Norfolk timetable sources in {raw_dir}')
    routes = {}
    for route, url in manifest.items():
        if not re.fullmatch(r'(CEN|DER|EDE) [1-5]\d{2}', route) or not isinstance(url, str):
            raise ValueError(f'Invalid Norfolk timetable source: {route!r}')
        path = raw_dir / f'{route.replace(" ", "")}.pdf'
        routes[route] = parse_route_pdf(path.read_bytes(), route, url, today)
    return routes


def report_source_differences(features, routes, path):
    """Record map-only and timetable-only stop identities for review."""
    mapped, published = {}, {}
    for feature in features:
        attrs = feature.get('attributes') or {}
        route = f'{str(attrs.get("OperatingCentre") or "").strip().upper()} {str(attrs.get("RouteNumber") or "").strip()}'
        village, stop = attrs.get('Village') or '', attrs.get('StopName') or ''
        mapped[(route, normalise_key(village), normalise_key(stop))] = (route, village, stop)
    for route, timetable in routes.items():
        for village, stop, *_ in timetable['stops']:
            published[(route, normalise_key(village), normalise_key(stop))] = (route, village, stop)
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['source', 'route', 'community', 'stop'])
        for label, entries, other in (('map_only', mapped, published), ('timetable_only', published, mapped)):
            for key in sorted(entries.keys() - other.keys()):
                writer.writerow([label, *entries[key]])
    logging.warning('Norfolk source differences: %d map-only, %d timetable-only; see %s',
                    len(mapped.keys() - published.keys()), len(published.keys() - mapped.keys()), path)


def fetch_features(raw_dir):
    """Download every ArcGIS page and verify its count and object identities."""
    query = f'{ARCGIS_LAYER_URL}?where=1%3D1&f=json'
    count_data = json.loads(save_raw(raw_dir, 'count.json', query + '&returnCountOnly=true'))
    count = count_data.get('count')
    if not isinstance(count, int) or isinstance(count, bool) or count <= 0:
        raise ValueError(f'Norfolk layer has no valid stop count: {count_data}')
    features, object_ids = [], set()
    while len(features) < count:
        offset = len(features)
        url = (query + f'&outFields=*&outSR=4326&orderByFields=OBJECTID'
               f'&resultOffset={offset}&resultRecordCount=1000')
        data = json.loads(save_raw(raw_dir, f'arcgis_layer16_offset_{offset}.json', url))
        page = data.get('features')
        if not isinstance(page, list) or not page:
            raise ValueError(f'Norfolk layer ended after {offset} of {count} stops: {data.get("error")}')
        for feature in page:
            object_id = (feature.get('attributes') or {}).get('OBJECTID')
            if object_id is None or object_id in object_ids:
                raise ValueError(f'Norfolk layer contains a missing or duplicate object ID: {object_id}')
            object_ids.add(object_id)
        features.extend(page)
        if len(features) > count:
            raise ValueError(f'Norfolk layer returned more than its reported {count} stops')
    return features


def build_stops(features, routes, geocoder):
    map_routes = set()
    locations = {}
    for feature in features:
        attrs = feature.get('attributes') or {}
        route = f'{str(attrs.get("OperatingCentre") or "").strip().upper()} {str(attrs.get("RouteNumber") or "").strip()}'
        map_routes.add(route)
        key = (route, normalise_key(attrs.get('Village')), normalise_key(attrs.get('StopName')))
        geometry = feature.get('geometry') or {}
        if all(key) and geometry:
            try:
                x, y = float(geometry['x']), float(geometry['y'])
            except (KeyError, TypeError, ValueError):
                logging.warning('%s / %s / %s has invalid council map coordinates', route, key[1], key[2])
                continue
            if not (math.isfinite(x) and math.isfinite(y) and -180 <= x <= 180 and -90 <= y <= 90):
                logging.warning('%s / %s / %s has invalid council map coordinates', route, key[1], key[2])
                continue
            locations.setdefault(key, set()).add((x, y))
    missing, extra = map_routes - routes.keys(), routes.keys() - map_routes
    if missing or extra:
        logging.warning('Norfolk map and timetable routes differ: map only %s; PDF only %s',
                        sorted(missing), sorted(extra))

    stops = []
    for route, timetable in routes.items():
        centre, route_number = route.split()
        by_day = {}
        for visit in timetable['visits']:
            by_day.setdefault(visit.strftime('%A'), []).append(visit)
        for village, stop_name, arrival, departure, postcode in timetable['stops']:
            postcode = source_postcode(postcode, route, stop_name)
            community, stop = tidy_name(village), tidy_name(stop_name)
            address = f'{stop}, {community}' if stop != community else community
            matches = locations.get((route, normalise_key(village), normalise_key(stop_name)), set())
            if len(matches) == 1:
                x, y = next(iter(matches))
                geocoder.remember_stop(AUTHORITY_NAME, community, stop, x, y, postcode=postcode,
                                       source='council_gis', source_url=ARCGIS_LAYER_URL)
            elif len(matches) > 1:
                logging.warning('%s / %s / %s has ambiguous council map points', route, community, stop)
            location = geocoder.resolve(AUTHORITY_NAME, community, stop, postcode=postcode, address=address)
            for day, visits in by_day.items():
                visits = sorted(set(visits))
                interval = 4 if all((visit - visits[0]).days % 28 == 0 for visit in visits) else 1
                slots = (visits[-1] - visits[0]).days // (interval * 7)
                exceptions = [visits[0] + timedelta(weeks=interval * i) for i in range(slots + 1)
                              if visits[0] + timedelta(weeks=interval * i) not in visits]
                stops.append({
                    'Local authority': AUTHORITY_NAME, 'Local authority code': AUTHORITY_CODE,
                    'Mobile name': VEHICLE_MAP[centre], 'Route': f'{VEHICLE_MAP[centre]} Route {route_number}',
                    'Community': community, 'Stop': stop, 'Address': address,
                    'Postcode': source_postcode(location.get('postcode') or postcode, route, stop_name),
                    'GeoX': location.get('geox', ''),
                    'GeoY': location.get('geoy', ''), 'Day': day,
                    'Type': 'Private' if any(word in stop.lower() for word in ('school', 'nursery')) else 'Public',
                    'Arrival': arrival, 'Departure': departure, 'Frequency': f'FREQ=WEEKLY;INTERVAL={interval}',
                    'Start': visits[0].isoformat(), 'End': visits[-1].isoformat(),
                    'Exceptions': ','.join(visit.isoformat() for visit in exceptions),
                    'Timetable': timetable['source_url'],
                })
    return stops


def run(archive=None):
    today = date.today()
    raw_dir = RAW_DIR / today.isoformat()
    routes = load_timetables(archive, today) if archive else fetch_timetables(raw_dir, today)
    features = fetch_features(raw_dir)
    report_source_differences(features, routes, raw_dir / 'source_differences.csv')
    geocoder = Geocoder()
    stops = build_stops(features, routes, geocoder)
    geocoder.save_caches()
    create_mobile_library_file('norfolk.csv', stops)
    print(f'Extracted {len(stops)} dated Norfolk records from {len(routes)} timetable PDFs.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Build Norfolk mobile library data.')
    parser.add_argument('--archive', type=Path, help='Use a reviewed timetable archive with source URLs')
    run(parser.parse_args().archive)
