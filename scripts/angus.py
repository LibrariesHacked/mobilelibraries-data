"""
Angus Council (ANGUSalive) Mobile Library Ingestion Script.
Downloads live 2026/2027 timetable PDF for Van 1 (Isla) and Van 2 (Glen),
parses stop tables, resolves coordinates via Geocoder,
validates against Frictionless Schema, and updates services.csv.
"""

import argparse
import os
import re
import csv
import io
import time
import requests
from datetime import date
from pathlib import Path
import pdfplumber

from _common import create_mobile_library_file
from geocoder import Geocoder

AUTHORITY_NAME = 'Angus'
AUTHORITY_CODE = 'S12000041'
SLUG = 'angus'
DATE_DIR = '2026-11-18'
RAW_DIR = Path('raw') / SLUG / DATE_DIR
DATA_FILE = Path('data') / f'{SLUG}.csv'
BASE_URL = 'https://angusalive.scot/libraries/mobile-library/'
PDF_URL = 'https://angusalive.scot/wp-content/uploads/2026/10/Mobile-Library-Timetable-Aut-2026-Spring-2027-.pdf'
HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}


def download_raw_pdf():
    """Download the Angus timetable PDF to RAW_DIR if missing and return its local Path."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    filepath = RAW_DIR / 'Mobile-Library-Timetable-Aut-2026-Spring-2027-.pdf'
    if not filepath.exists():
        print('Downloading Angus timetable PDF...')
        r = requests.get(PDF_URL, headers=HEADERS, timeout=20)
        r.raise_for_status()
        filepath.write_bytes(r.content)
    return filepath


def extract_angus_location(loc_raw):
    """Split a raw Angus location string into (community, stop) via parentheses or '/'."""
    # e.g. "Wellbank (Gagiebank)", "Inverarity (by school)*", "Edzell (Memorial Hall)", "Lunanhead (Midrow)"
    # Strip footnote symbols (*, ^, ellipsis) and trailing punctuation
    clean = re.sub(r'[\*\^…]+', '', loc_raw).strip()
    clean = re.sub(r'[\.\s]+$', '', clean)

    if '(' in clean and ')' in clean:
        parts = clean.split('(', 1)
        comm = parts[0].strip()
        stop = parts[1].replace(')', '').strip()
    elif '/' in clean:
        parts = clean.split('/', 1)
        comm = parts[0].strip()
        stop = parts[1].strip()
    else:
        comm = clean
        stop = clean
    return comm, stop


MONTHS = {m: i for i, m in enumerate(['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], 1)}
DAY_HEADING_RE = re.compile(r'(MONDAY|TUESDAY|WEDNESDAY|THURSDAY|FRIDAY)\s+DATES', re.IGNORECASE)
VISIT_DATE_RE = re.compile(
    r'\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{1,2})\b(\s+no run\b)?',
    re.IGNORECASE,
)


def listed_schedule(table, year, day):
    """Read published fortnightly dates and explicit cancellations from a table."""
    lines = []
    for row in table:
        if row[1] and re.search(r'\d{1,2}[:.]\d{2}\s*[-–]', row[1]):
            break
        lines.append(row[0] or '')
    dates = []
    for month, d, cancelled in VISIT_DATE_RE.findall(' '.join(lines)):
        month = MONTHS[month.title()]
        if dates and month < dates[-1][0].month:
            year += 1
        dates.append((date(year, month, int(d)), bool(cancelled)))
    if not dates or any(d.strftime('%A') != day for d, _ in dates):
        raise ValueError(f'Invalid or missing Angus dates for {day}')
    if any((b[0] - a[0]).days != 14 for a, b in zip(dates, dates[1:])):
        raise ValueError(f'Angus {day} dates do not form a fortnightly sequence')
    visits = [d for d, cancelled in dates if not cancelled]
    if not visits:
        raise ValueError(f'No Angus visits listed for {day}')
    exceptions = [d.isoformat() for d, cancelled in dates if cancelled and visits[0] <= d <= visits[-1]]
    return visits[0].isoformat(), visits[-1].isoformat(), ','.join(exceptions)


def parse_angus_pdf(filepath):
    """Extract raw stop dicts from the two-page Angus PDF tables by van, week, day and first listed visit."""
    stops = []
    with pdfplumber.open(filepath) as pdf:
        for p_idx, page in enumerate(pdf.pages):
            # Page 0 holds Van 1 (Isla); page 1 holds Van 2 (Glen)
            van_name = 'Van 1 - Isla' if p_idx == 0 else 'Van 2 - Glen'
            year = int(re.search(r'Beginning[^\n]*?(\d{4})', page.extract_text()).group(1))

            for page_table, table in zip(page.find_tables(), page.extract_tables()):
                # Week 1 is the left-hand column and Week 2 the right-hand column
                week = 'Week 1' if page_table.bbox[0] < page.width / 2 else 'Week 2'
                day = DAY_HEADING_RE.search(table[0][0]).group(1).capitalize()
                start, end, exceptions = listed_schedule(table, year, day)

                for row in table:
                    if len(row) < 2 or not row[1]:
                        continue
                    time_raw = row[1].strip()
                    # Match arrival-departure time range separated by hyphen or en-dash
                    m = re.search(r'(\d{1,2}:\d{2})\s*[-–]\s*(\d{1,2}:\d{2})', time_raw)
                    if not m:
                        continue

                    arr, dep = m.group(1), m.group(2)
                    loc_raw = row[0].strip()
                    comm, stop_name = extract_angus_location(loc_raw)

                    route_name = f"{van_name} - {week} - {day}"
                    address = f"{stop_name}, {comm}, Angus"

                    stops.append({
                        'mobile': van_name,
                        'route': route_name,
                        'community': comm,
                        'stop': stop_name,
                        'address': address,
                        'arrival': arr,
                        'departure': dep,
                        'day': day,
                        'week': week,
                        'start': start,
                        'end': end,
                        'exceptions': exceptions,
                    })

    return stops


def refresh_archived_schedule():
    """Reconcile route labels and dates without changing existing location data."""
    source = parse_angus_pdf(RAW_DIR / 'Mobile-Library-Timetable-Aut-2026-Spring-2027-.pdf')
    fields = ('mobile', 'day', 'arrival', 'departure', 'start')
    lookup = {tuple(stop[field] for field in fields): stop for stop in source}
    if len(lookup) != len(source):
        raise ValueError('Duplicate Angus timetable identities in the archived PDF')
    with DATA_FILE.open(encoding='utf-8', newline='') as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != len(source):
        raise ValueError('Angus stop count differs from the archived PDF; review before refreshing')
    def clean(text):
        return re.sub(r'[^a-z0-9]', '', text.lower())

    for row in rows:
        key = (row['mobile_name'], row['day'], row['arrival'], row['departure'], row['start'])
        stop = lookup.pop(key, None)
        if stop is None:
            raise ValueError(f'Angus stop differs from the archived PDF: {key}')
        for field in ('community', 'stop'):
            if clean(row[field]) != clean(stop[field]):
                raise ValueError(f'Angus {field} differs from the archived PDF: {key}')
        for field in ('route', 'start', 'end', 'exceptions'):
            row[field] = stop[field]
    if lookup:
        raise ValueError('Some Angus source stops were not matched')
    create_mobile_library_file('angus.csv', rows)


def run():
    """Fetch and parse the Angus timetable PDF, geocode stops, write data/angus.csv, and update services.csv."""
    print('=== Starting Angus Mobile Library Ingestion ===')
    pdf_path = download_raw_pdf()
    raw_stops = parse_angus_pdf(pdf_path)
    print(f'Extracted {len(raw_stops)} stops from Angus PDF.')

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
            'Mobile name': s['mobile'],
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
            'Frequency': 'FREQ=WEEKLY;INTERVAL=2',
            'Start': s['start'],
            'End': s['end'],
            'Exceptions': s['exceptions'],
            'Timetable': PDF_URL
        })

    geocoder.save_caches()
    print(f'Writing {len(processed_stops)} stops to {DATA_FILE}...')
    create_mobile_library_file('angus.csv', processed_stops)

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
                    row['source_url'] = PDF_URL
                    row['source_format'] = 'PDF'
                    row['last_checked'] = '2026-11-18'
                    row['last_updated'] = '2026-11-18'
                    row['notes'] = f'Verified 2026/2027 routes: {len(processed_stops)} stops across Van 1 (Isla) and Van 2 (Glen).'
                rows.append(row)
        with open(services_path, mode='w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    print('Angus ingestion completed successfully.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Build Angus mobile library data.')
    parser.add_argument('--refresh-archived-schedule', action='store_true',
                        help='Update route labels and dates while retaining current locations.')
    args = parser.parse_args()
    if args.refresh_archived_schedule:
        refresh_archived_schedule()
    else:
        run()
