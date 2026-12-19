"""
North Yorkshire Council Mobile Library Ingestion Script.
Downloads live timetable schedule from North Yorkshire Council website,
parses community stops across the 4-week rotating schedule,
resolves coordinates, validates against Frictionless Schema, and updates services.csv.
"""

import os
import re
import csv
import json
import time
import requests
from datetime import date, datetime, timedelta
from pathlib import Path
from bs4 import BeautifulSoup

from _common import clean_time_24h, create_mobile_library_file
from geocoder import Geocoder
from start_dates import WEEKDAYS

AUTHORITY_NAME = 'North Yorkshire'
AUTHORITY_CODE = 'E06000065'
SLUG = 'north_yorkshire'
DATE_DIR = datetime.now().strftime('%Y-%m-%d')
RAW_DIR = Path('raw') / SLUG / DATE_DIR
DATA_FILE = Path('data') / f'{SLUG}.csv'
BASE_URL = 'https://www.northyorks.gov.uk/leisure-tourism-and-culture/libraries/local-libraries/mobile-library'
HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}


def download_raw_page():
    """Download the North Yorkshire mobile library HTML page to RAW_DIR and return its Path."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    filepath = RAW_DIR / 'mobile_library.html'
    print(f'Downloading North Yorkshire mobile library page...')
    r = requests.get(BASE_URL, headers=HEADERS, timeout=20)
    r.raise_for_status()
    filepath.write_text(r.text, encoding='utf-8')
    return filepath


MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August',
          'September', 'October', 'November', 'December']
TIME_RE = re.compile(r'midday|noon|\d{1,2}(?:[.:]\d{2})?\s*[ap]m', re.I)
# Each stop is visited once per 4-week cycle (the listed dates of any stop are 4 weeks apart)
CYCLE_WEEKS = 4


def parse_times(time_col):
    """Parse '10am to midday' or '1:45pm 2:15pm' into ('HH:MM', 'HH:MM'), or ('', '') if not a time range."""
    found = [clean_time_24h(t) for t in TIME_RE.findall(time_col)]
    return (found[0], found[1]) if len(found) == 2 else ('', '')


def extract_location(loc_raw):
    """Split a raw location string on ' - ' or ',' into (community, stop), defaulting both to the full string."""
    clean = re.sub(r'\s+', ' ', loc_raw).strip()
    if ' - ' in clean:
        parts = clean.split(' - ', 1)
        comm = parts[0].strip()
        stop = parts[1].strip()
    elif ',' in clean:
        parts = clean.split(',', 1)
        comm = parts[0].strip()
        stop = parts[1].strip()
    else:
        comm = clean
        stop = clean
    return comm, stop


def parse_visits(filepath):
    """Dated visits from the monthly tables ('December 2026' heading, then Date/Location/Time rows).

    Cancelled, closed and 'No route' rows are skipped.
    """
    soup = BeautifulSoup(filepath.read_text(encoding='utf-8'), 'html.parser')
    visits = []
    for table in soup.find_all('table'):
        heading = table.find_previous(['h2', 'h3'])
        month_year = re.search(r'(' + '|'.join(MONTHS) + r')\s+(\d{4})', heading.get_text(' ', strip=True)) if heading else None
        if not month_year:
            continue
        month, year = MONTHS.index(month_year.group(1)) + 1, int(month_year.group(2))
        for tr in table.find_all('tr')[1:]:
            cols = [c.get_text(strip=True) for c in tr.find_all(['td', 'th'])]
            if len(cols) < 3:
                continue
            if any(w in ' '.join(cols).lower() for w in ['cancelled', 'no route', 'closed', 'holiday']):
                continue
            arr, dep = parse_times(cols[2])
            date_match = re.fullmatch(r'(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\s+(\d{1,2})', cols[0].strip(), re.I)
            if not date_match or not arr:
                continue
            visit_date = date(year, month, int(date_match.group(2)))
            comm, stop_name = extract_location(cols[1])
            visits.append({'date': visit_date, 'community': comm, 'stop': stop_name, 'arrival': arr, 'departure': dep})
    return visits


def parse_schedule(filepath):
    """Stops from the dated timetable: one per stop, with the 4-week cycle week it is in and its start date.

    Weeks are numbered from the first week listed (Week 1 = the week of the first visit on the page). The
    council skips whole weeks (e.g. Christmas) so the cycle shifts; each stop's start is the first visit
    from which every later listed visit is a multiple of 4 weeks on, so start + frequency gives the real dates.
    """
    visits = parse_visits(filepath)
    mondays = sorted({v['date'] - timedelta(days=v['date'].weekday()) for v in visits})
    week_of = {m: i % CYCLE_WEEKS + 1 for i, m in enumerate(mondays)}

    by_stop = {}
    for v in sorted(visits, key=lambda v: v['date']):
        by_stop.setdefault((v['community'], v['stop'].lower()), []).append(v)

    stops = []
    for group in by_stop.values():
        start = next(v for i, v in enumerate(group) if all((w['date'] - v['date']).days % (7 * CYCLE_WEEKS) == 0 for w in group[i:]))
        latest = group[-1]
        day = WEEKDAYS[start['date'].weekday()]
        monday = start['date'] - timedelta(days=start['date'].weekday())
        stops.append({
            'route': f"Week {week_of[monday]} {day}",
            'community': latest['community'],
            'stop': latest['stop'],
            'address': f"{latest['stop']}, {latest['community']}, North Yorkshire",
            'arrival': latest['arrival'],
            'departure': latest['departure'],
            'day': day,
            'start': start['date'].isoformat(),
        })
    return stops


def run():
    """Download and parse the North Yorkshire timetable, geocode stops, write data/north_yorkshire.csv, and update services.csv."""
    print('=== Starting North Yorkshire Mobile Library Ingestion ===')
    filepath = download_raw_page()
    raw_stops = parse_schedule(filepath)
    print(f'Extracted {len(raw_stops)} distinct stops from North Yorkshire timetable.')

    geocoder = Geocoder()
    processed_stops = []

    for s in raw_stops:
        comm = s['community']
        stop_name = s['stop']
        addr = s['address']

        geo = geocoder.resolve(AUTHORITY_NAME, comm, stop_name, address=addr)
        geox = geo.get('geox', '')
        geoy = geo.get('geoy', '')
        pc = geo.get('postcode', '')

        processed_stops.append({
            'Local authority': AUTHORITY_NAME,
            'Local authority code': AUTHORITY_CODE,
            'Mobile name': 'Supermobile Library',
            'Route': s['route'],
            'Community': comm,
            'Stop': stop_name,
            'Address': addr,
            'Postcode': pc,
            'GeoX': geox,
            'GeoY': geoy,
            'Day': s['day'],
            'Type': 'Public',
            'Arrival': s['arrival'],
            'Departure': s['departure'],
            'Frequency': f'FREQ=WEEKLY;INTERVAL={CYCLE_WEEKS}',
            'Start': s['start'],
            'End': '',
            'Exceptions': '',
            'Timetable': BASE_URL
        })

    geocoder.save_caches()
    print(f'Writing {len(processed_stops)} stops to {DATA_FILE}...')
    create_mobile_library_file('north_yorkshire.csv', processed_stops)

    # Update services.csv
    services_path = Path('services.csv')
    if services_path.exists():
        rows = []
        with open(services_path, mode='r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            fieldnames = reader.fieldnames
            for row in reader:
                if row['dataset_slug'] == SLUG and row['local_authority_code'] == AUTHORITY_CODE:
                    row['has_mobile_service'] = 'Yes'
                    row['status'] = 'Active Verified'
                    row['source_url'] = BASE_URL
                    row['source_format'] = 'HTML'
                    row['last_checked'] = '2026-11-19'
                    row['last_updated'] = '2026-11-19'
                    row['notes'] = f'Verified 2026 routes: {len(processed_stops)} stops across monthly schedule.'
                rows.append(row)
        with open(services_path, mode='w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    print('North Yorkshire ingestion completed successfully.')


if __name__ == '__main__':
    run()
