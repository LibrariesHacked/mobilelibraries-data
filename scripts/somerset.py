"""
Somerset Council Mobile Library Ingestion Script.
Downloads live 2026/2027 timetable PDF from Somerset Council SharePoint,
parses stops across Routes A through P, resolves coordinates,
validates against Frictionless Schema, and updates services.csv.
"""

from _common import normalise_postcode
import os
import argparse
import re
import csv
import json
import time
import requests
from pathlib import Path
import pdfplumber
from datetime import date, timedelta
from urllib.parse import urlsplit
from bs4 import BeautifulSoup

from _common import create_mobile_library_file, normalise_postcode, clean_time_24h
from geocoder import Geocoder
from start_dates import WEEKDAYS

AUTHORITY_NAME = 'Somerset'
AUTHORITY_CODE = 'E06000066'
SLUG = 'somerset'
DATE_DIR = '2026-11-19'
RAW_DIR = Path('raw') / SLUG / DATE_DIR
DATA_FILE = Path('data') / f'{SLUG}.csv'
BASE_URL = 'https://www.somerset.gov.uk/libraries/mobile-library/'
PDF_URL = 'https://somersetcc.sharepoint.com/:b:/s/SCCPublic/IQCQQznyk9LhS6pip2rMbDLgAYEo6UFVjVJKtZidzpPCTF4?download=1'
MONTHS = {m: n for n, m in enumerate(['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], 1)}
HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}


def download_raw_pdf():
    """Verify that the current published timetable still matches the archived PDF."""
    filepath = RAW_DIR / 'mobile_library_routes_2026_2027.pdf'
    page = requests.get(BASE_URL, headers=HEADERS, timeout=25)
    page.raise_for_status()
    links = [a.get('href', '') for a in BeautifulSoup(page.content, 'html.parser').select('a[href]')
             if 'mobile library routes' in a.get_text(' ', strip=True).lower()]
    expected = urlsplit(PDF_URL)
    matches = [link for link in links if (urlsplit(link).netloc, urlsplit(link).path)
               == (expected.netloc, expected.path)]
    if len(links) != 1 or len(matches) != 1:
        raise ValueError('Somerset timetable link changed; review and archive the new source before ingesting')
    response = requests.get(matches[0], headers=HEADERS, timeout=25)
    response.raise_for_status()
    if not filepath.exists() or response.content != filepath.read_bytes():
        raise ValueError('Somerset timetable PDF changed or archive is missing; review and archive it before ingesting')
    return filepath


def parse_time_str(t_str):
    """Normalise time string to 24-hour HH:MM format using clean_time_24h."""
    return clean_time_24h(t_str)




def parse_visit_dates(page, day):
    """Visit dates from the 'Visits on <day>s - every 4 weeks' table at the foot of a route page.

    The table's columns interleave in the page text, so each date is read from word positions
    and takes its year from the column header above it.
    """
    words = page.extract_words()
    top = next((w['top'] for w in words if w['text'] == 'Visits'), None)
    if top is None:
        raise ValueError('No visit dates table on route page')
    words = [w for w in words if w['top'] > top + 3]
    headers = [w for w in words if re.fullmatch(r'20\d\d', w['text'])]
    dates = []
    for w in words:
        if not re.fullmatch(r'\d{1,2}', w['text']):
            continue
        month = [m for m in words if m['text'] in MONTHS and abs(m['top'] - w['top']) < 4 and 0 < m['x0'] - w['x1'] < 12]
        if len(month) != 1 or not headers:
            raise ValueError(f"Cannot read visit date near {w['text']!r}")
        year = min(headers, key=lambda h: abs(h['x0'] - w['x0']))['text']
        dates.append(date(int(year), MONTHS[month[0]['text']], int(w['text'])))
    dates.sort()
    if not dates or any(d.strftime('%A') != day for d in dates):
        raise ValueError(f'Visit dates {dates} are not all on {day}')
    return dates


def visit_cycle(dates, as_of=None):
    """Select the current or next published four-week cycle, including missed visits."""
    if not dates or sorted(set(dates)) != dates:
        raise ValueError('Visit dates must be nonempty, unique and in order')
    as_of = as_of or date.today()
    cycles = [[dates[0]]]
    for visit in dates[1:]:
        if (visit - cycles[-1][0]).days % 28:
            cycles.append([])
        cycles[-1].append(visit)
    cycle = next((visits for visits in cycles if visits[-1] >= as_of), None)
    if cycle is None:
        raise ValueError(f'No Somerset visit dates remain on or after {as_of}')
    slots = [cycle[0] + timedelta(days=28 * k)
             for k in range((cycle[-1] - cycle[0]).days // 28 + 1)]
    return cycle[0], cycle[-1], [d for d in slots if d not in cycle]


def parse_somerset_pdf(filepath, as_of=None):
    """Parse timetable route pages from the Somerset PDF and return a list of raw stop dicts."""
    # Postcodes may have a stray space in the outward code ('TA 24 7QY'); time ranges use '.' or ':'
    postcode_re = re.compile(r'([A-Z]{1,2}\s?\d[A-Z\d]?\s*\d[A-Z]{2})\b')
    time_re = re.compile(r'(\d{1,2}[.:]\d{2})\s*[-–—]\s*(\d{1,2}[.:]\d{2})')

    stops = []
    with pdfplumber.open(filepath) as pdf:
        # Pages 0-1 are cover/intro; Route A starts on page index 2
        for page in pdf.pages[2:]:
            lines = [l.strip() for l in (page.extract_text() or '').split('\n') if l.strip()]
            intro_end = next((n for n, l in enumerate(lines) if 'Somerset Direct' in l), None)
            if intro_end is None:
                raise ValueError('Route page without the standard intro text')
            header = ' '.join(lines[:intro_end - 1])
            m_route = re.search(r'Route\s+([A-Z])\b', header)
            day = next((d for d in WEEKDAYS if d.lower() in header.lower()), None)
            if not m_route or not day:
                raise ValueError(f'Cannot read route letter and day from {header!r}')
            route_name = f'Route {m_route.group(1)} - {day}'
            start, end, exceptions = visit_cycle(parse_visit_dates(page, day), as_of)

            current_comm = ''
            for line in lines[intro_end + 1:]:
                if line.startswith('Visits on'):
                    break
                m_time = time_re.search(line)
                if not m_time:
                    current_comm = line  # a community heading
                elif 'lunch' not in line.lower():
                    m_pc = postcode_re.search(line)
                    # stops without a postcode (nurseries, a village hall) are listed under their community
                    stop_name = line[:(m_pc or m_time).start()].strip()
                    pc = normalise_postcode(m_pc.group(1)) if m_pc else ''
                    comm = current_comm or stop_name
                    address = f"{stop_name}, {comm}, Somerset"
                    if pc:
                        address += f", {pc}"

                    stops.append({
                        'route': route_name,
                        'community': comm,
                        'stop': stop_name,
                        'address': address,
                        'postcode': pc,
                        'arrival': parse_time_str(m_time.group(1)),
                        'departure': parse_time_str(m_time.group(2)),
                        'day': day,
                        'start': start.isoformat(),
                        'end': end.isoformat(),
                        'exceptions': ','.join(d.isoformat() for d in exceptions),
                    })

    return stops


def refresh_archived_schedule(as_of=None):
    """Refresh dates only from the archived PDF, retaining the existing stop locations."""
    source = parse_somerset_pdf(RAW_DIR / 'mobile_library_routes_2026_2027.pdf', as_of)
    fields = ('route', 'community', 'stop', 'day', 'arrival', 'departure')
    lookup = {tuple(stop[field] for field in fields): stop for stop in source}
    if len(lookup) != len(source):
        raise ValueError('Duplicate Somerset stop identities in the archived PDF')
    with DATA_FILE.open(encoding='utf-8', newline='') as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != len(source):
        raise ValueError('Somerset stop count differs from the archived PDF; review before refreshing')
    for row in rows:
        key = tuple(row[field] for field in fields)
        stop = lookup.pop(key, None)
        if stop is None:
            raise ValueError(f'Somerset stop differs from the archived PDF: {key}')
        for field in ('start', 'end', 'exceptions'):
            row[field] = stop[field]
    if lookup:
        raise ValueError('Some Somerset source stops were not matched')
    create_mobile_library_file('somerset.csv', rows)


def run():
    """Download and parse the Somerset PDF, geocode stops, write data/somerset.csv, and update services.csv."""
    print('=== Starting Somerset Mobile Library Ingestion ===')
    filepath = download_raw_pdf()
    raw_stops = parse_somerset_pdf(filepath)
    print(f'Extracted {len(raw_stops)} stops from Somerset PDF.')

    geocoder = Geocoder()
    processed_stops = []

    for s in raw_stops:
        comm = s['community']
        stop_name = s['stop']
        pc = s['postcode']
        addr = s['address']

        geo = geocoder.resolve(AUTHORITY_NAME, comm, stop_name, postcode=pc, address=addr)
        geox = geo.get('geox', '')
        geoy = geo.get('geoy', '')
        final_pc = pc or geo.get('postcode') or ''

        processed_stops.append({
            'Local authority': AUTHORITY_NAME,
            'Local authority code': AUTHORITY_CODE,
            'Mobile name': 'Somerset Mobile Library',
            'Route': s['route'],
            'Community': comm,
            'Stop': stop_name,
            'Address': addr,
            'Postcode': final_pc,
            'GeoX': geox,
            'GeoY': geoy,
            'Day': s['day'],
            'Type': 'Public',
            'Arrival': s['arrival'],
            'Departure': s['departure'],
            'Frequency': 'FREQ=WEEKLY;INTERVAL=4',
            'Start': s['start'],
            'End': s['end'],
            'Exceptions': s['exceptions'],
            'Timetable': BASE_URL
        })

    geocoder.save_caches()
    print(f'Writing {len(processed_stops)} stops to {DATA_FILE}...')
    create_mobile_library_file('somerset.csv', processed_stops)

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
                    row['source_format'] = 'PDF'
                    row['last_checked'] = '2026-11-19'
                    row['last_updated'] = '2026-11-19'
                    row['notes'] = f'Verified 2026/2027 routes: {len(processed_stops)} stops across Routes A through P.'
                rows.append(row)
        with open(services_path, mode='w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    print('Somerset ingestion completed successfully.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Refresh Somerset mobile library data.')
    parser.add_argument('--refresh-archived-schedule', action='store_true',
                        help='Update dates from the archived PDF without downloading or geocoding; verify the source separately')
    args = parser.parse_args()
    if args.refresh_archived_schedule:
        print('Using the archived timetable without checking the current council source.')
        refresh_archived_schedule()
    else:
        run()
