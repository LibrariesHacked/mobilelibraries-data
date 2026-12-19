"""
Cambridgeshire County Council Mobile Library Ingestion Script.
Harvests all live pre-geocoded mobile library stops via the Contensis Delivery API,
validates against Frictionless Schema, and updates services.csv.
"""

import os
import re
import csv
import json
import time
import requests
from datetime import date
from pathlib import Path

from _common import create_mobile_library_file, normalise_postcode
from geocoder import Geocoder, normalise_key
from start_dates import first_visit_date

AUTHORITY_NAME = 'Cambridgeshire'
AUTHORITY_CODE = 'E10000003'
SLUG = 'cambridgeshire'
DATE_DIR = date.today().isoformat()
RAW_DIR = Path('raw') / SLUG / DATE_DIR
DATA_FILE = Path('data') / f'{SLUG}.csv'
BASE_URL = 'https://www.cambridgeshire.gov.uk/residents/libraries-leisure-culture/libraries/visit-a-library/mobile-libraries/find-a-mobile-library-stop'
API_URL = 'https://api-cambscc.cloud.contensis.com/api/delivery/projects/cambridgeshire/entries/search'
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)',
}


def download_raw_entries():
    """Return deduplicated mobileLibrary entries from the local JSON cache or Contensis Delivery API."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    raw_file = RAW_DIR / 'mobile_libraries.json'
    if raw_file.exists():
        raw_items = json.loads(raw_file.read_text(encoding='utf-8'))
        if not raw_items or any((it.get('sys') or {}).get('versionStatus') != 'published'
                                for it in raw_items):
            raise ValueError('Cambridgeshire archive is empty or includes unpublished entries')
        ids = [(it.get('sys') or {}).get('id') for it in raw_items]
        if any(not sid for sid in ids) or len(set(ids)) != len(ids):
            raise ValueError('Cambridgeshire archive has missing or duplicate entry IDs')
        return raw_items

    access_token = os.environ.get('CAMBRIDGESHIRE_ACCESS_TOKEN')
    if not access_token:
        raise RuntimeError('Set CAMBRIDGESHIRE_ACCESS_TOKEN to refresh from the Cambridgeshire API')
    headers = {**HEADERS, 'accessToken': access_token}

    all_items = []
    seen_ids = set()
    page_index = 0
    page_size = 400
    expected_count = None
    fetched_count = 0

    while True:
        params = {
            'pageSize': page_size,
            'pageIndex': page_index,
            'where': json.dumps([{'field': 'sys.contentTypeId', 'equalTo': 'mobileLibrary'}])
        }
        print(f'Fetching page {page_index} from Contensis Delivery API...')
        r = requests.get(API_URL, params=params, headers=headers, timeout=20)
        r.raise_for_status()
        data = r.json()
        items = data.get('items')
        total = data.get('totalCount')
        if not isinstance(total, int) or total <= 0 or not isinstance(items, list):
            raise ValueError('Cambridgeshire API returned an invalid result count or page')
        if expected_count is None:
            expected_count = total
        if total != expected_count or not items:
            raise ValueError('Cambridgeshire API returned an incomplete or changing result set')
        fetched_count += len(items)
        for it in items:
            sys = it.get('sys') or {}
            if sys.get('versionStatus') != 'published':
                continue
            sid = sys.get('id')
            if not sid or sid in seen_ids:
                raise ValueError('Cambridgeshire API has missing or duplicated published entry IDs')
            seen_ids.add(sid)
            all_items.append(it)
        if fetched_count == expected_count:
            break
        if fetched_count > expected_count:
            raise ValueError('Cambridgeshire API returned more entries than its reported count')
        page_index += 1

    if not all_items:
        raise ValueError('Cambridgeshire API returned no published stops')
    print(f'Fetched {len(all_items)} total entries from Contensis.')
    raw_file.write_text(json.dumps(all_items, indent=2), encoding='utf-8')
    print(f'Saved raw JSON to {raw_file}')
    return all_items




def parse_time_str(t_str):
    """Extract the first time value from a string and format it as zero-padded 'HH:MM'."""
    if not t_str:
        return ''
    cleaned = t_str.strip()
    match = re.search(r'(\d{1,2}):(\d{2})', cleaned)
    if match:
        h, m = int(match.group(1)), int(match.group(2))
        return f"{h:02d}:{m:02d}"
    return ''


def parse_cambridgeshire_items(items, today=None, issues=None):
    """Convert raw Contensis entries into schema-ready stop dicts and update the geocoder cache.

    Uses the council's published monthly weekday rules and distinguishes same-named map points.
    """
    stops = []
    geocoder = Geocoder()
    today = today or date.today()
    issues = issues if issues is not None else []
    point_groups = {}
    for it in items:
        city = (it.get('addressCity') or '').strip() or 'Cambridgeshire'
        stop = (it.get('addressLine1') or it.get('title') or city).strip()
        loc = it.get('location') or {}
        if loc.get('lon') is not None and loc.get('lat') is not None:
            key = (normalise_key(city), normalise_key(stop))
            point_groups.setdefault(key, set()).add((round(float(loc['lon']), 5),
                                                     round(float(loc['lat']), 5)))
    ambiguous = {key for key, points in point_groups.items() if len(points) > 1}
    seen_ambiguous = {}

    for it in items:
        city = (it.get('addressCity') or '').strip()
        line1 = (it.get('addressLine1') or '').strip()
        title = (it.get('title') or '').strip()

        comm = city or 'Cambridgeshire'
        stop_name = line1 or title or comm

        raw_pc = (it.get('addressPostcode') or '').strip()
        pc = normalise_postcode(raw_pc)

        loc = it.get('location') or {}
        lon = loc.get('lon')
        lat = loc.get('lat')

        arr = parse_time_str(it.get('arrivalTime') or '')
        dep = parse_time_str(it.get('departureTime') or '')
        if not arr or not dep or dep <= arr:
            raise ValueError(f'Cambridgeshire {comm} / {stop_name}: missing or invalid source times')

        # Day of week
        d_val = it.get('dayOfTheWeek')
        if isinstance(d_val, list) and len(d_val) == 1:
            day = d_val[0].capitalize()
        elif isinstance(d_val, str) and d_val:
            day = d_val.capitalize()
        else:
            raise ValueError(f'Cambridgeshire {comm} / {stop_name}: missing source weekday')

        route_id = it.get('route') or ''
        route_name = f"Route {route_id}" if route_id else "Cambridgeshire Mobile Route"

        day_abbr_map = {
            'Monday': 'MO', 'Tuesday': 'TU', 'Wednesday': 'WE',
            'Thursday': 'TH', 'Friday': 'FR', 'Saturday': 'SA', 'Sunday': 'SU'
        }
        day_abbr = day_abbr_map.get(day)
        if not day_abbr:
            raise ValueError(f'Cambridgeshire {comm} / {stop_name}: invalid weekday {day!r}')
        weeks_raw = it.get('weekOfTheMonth') or []
        if isinstance(weeks_raw, str):
            weeks_raw = [weeks_raw]
        week_nums = []
        for w in weeks_raw:
            m_w = re.search(r'([1-5])', str(w))
            if m_w:
                week_nums.append(m_w.group(1))

        freq_str = (it.get('frequency') or '').lower()
        if week_nums:
            bydays = ','.join(f"{wn}{day_abbr}" for wn in sorted(set(week_nums)))
            frequency = f"FREQ=MONTHLY;BYDAY={bydays}"
        elif 'fortnight' in freq_str or '2' in freq_str:
            raise ValueError(f'Cambridgeshire {comm} / {stop_name}: no dated fortnightly rota phase')
        elif 'week' in freq_str:
            frequency = 'FREQ=WEEKLY;INTERVAL=1'
        else:
            raise ValueError(f'Cambridgeshire {comm} / {stop_name}: missing supported recurrence')

        key = (normalise_key(comm), normalise_key(stop_name))
        if key in ambiguous:
            original = stop_name
            stop_name = f'{stop_name} ({route_name}, {arr})'
            identity = (normalise_key(comm), normalise_key(stop_name))
            if lon is not None and lat is not None:
                point = (round(float(lon), 5), round(float(lat), 5))
                if identity in seen_ambiguous and seen_ambiguous[identity] != point:
                    raise ValueError(f'Cambridgeshire {comm} / {stop_name}: source points remain ambiguous')
                seen_ambiguous[identity] = point
            issues.append(f'{comm} / {original}: distinct source coordinates; '
                          f'using {route_name} and {arr} to distinguish records')

        address = f"{stop_name}, {comm}, Cambridgeshire"
        if pc:
            address += f", {pc}"

        # Index in geocoder
        if lon and lat:
            geocoder.remember_stop(
                authority=AUTHORITY_NAME,
                community=comm,
                stop=stop_name,
                geox=lon,
                geoy=lat,
                postcode=pc,
                source='council_gis',
                source_url=API_URL
            )
        location = geocoder.resolve(AUTHORITY_NAME, comm, stop_name, pc, address)
        lon, lat = location.get('geox', ''), location.get('geoy', '')
        pc = location.get('postcode') or pc

        stops.append({
            'Local authority': AUTHORITY_NAME,
            'Local authority code': AUTHORITY_CODE,
            'Mobile name': 'Cambridgeshire Mobile Library',
            'Route': route_name,
            'Community': comm,
            'Stop': stop_name,
            'Address': address,
            'Postcode': pc,
            'GeoX': lon,
            'GeoY': lat,
            'Day': day,
            'Type': 'Public',
            'Arrival': arr,
            'Departure': dep,
            'Frequency': frequency,
            'Start': first_visit_date(today.isoformat(), day, frequency, route_name),
            'End': '',
            'Exceptions': '',
            'Timetable': BASE_URL
        })

    geocoder.save_caches()
    return stops


def run():
    """Fetch, parse, and write Cambridgeshire stop data to data/cambridgeshire.csv and update services.csv."""
    print('=== Starting Cambridgeshire Mobile Library Ingestion ===')
    items = download_raw_entries()
    issues = []
    stops = parse_cambridgeshire_items(items, issues=issues)
    print(f'Processed {len(stops)} stops from Cambridgeshire Delivery API.')
    issue_file = RAW_DIR / 'source_issues.csv'
    with issue_file.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['source_issue'])
        writer.writerows((issue,) for issue in issues)

    print(f'Writing {len(stops)} stops to {DATA_FILE}...')
    create_mobile_library_file('cambridgeshire.csv', stops)

    # Update services.csv
    services_path = Path('services.csv')
    if services_path.exists():
        rows = []
        with open(services_path, mode='r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            fieldnames = reader.fieldnames
            for row in reader:
                if row['dataset_slug'] == SLUG:
                    row['has_mobile_service'] = 'Yes'
                    row['status'] = 'Active Verified'
                    row['source_url'] = BASE_URL
                    row['source_format'] = 'Contensis API'
                    row['last_checked'] = date.today().isoformat()
                    row['last_updated'] = date.today().isoformat()
                    row['notes'] = f'Published Contensis API: {len(stops)} schedule records; source coordinate conflicts are reported.'
                rows.append(row)
        with open(services_path, mode='w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    print('Cambridgeshire ingestion completed successfully.')


if __name__ == '__main__':
    run()
