"""
Libraries NI (Northern Ireland) Mobile Library Ingestion Script.
Harvests all 14 mobile library routes across Northern Ireland from HTML pages
at https://www.librariesni.org.uk/libraries/mobile-libraries/,
parses schedules, resolves coordinates, validates against Frictionless Schema,
writes data/librariesni.csv, and updates services.csv.

Each page's table is a rota of "Week 1..N" stops. The page's own rota calendar
(events(...) in the page, drawn by /Scripts/cal.js) says when each week starts and
repeats it every N weeks, so N is the frequency and Week 1's start anchors `start`.
"""

import csv
import re
import time
from datetime import date, timedelta
from pathlib import Path

import requests
from bs4 import BeautifulSoup

from _common import create_mobile_library_file, normalise_postcode
from geocoder import Geocoder
from start_dates import first_visit_date

AUTHORITY_NAME = 'LibrariesNI'
AUTHORITY_CODE = 'N92000002'
SLUG = 'librariesni'
DATE_DIR = date.today().isoformat()
RAW_DIR = Path('raw') / SLUG / DATE_DIR
DATA_FILE = Path('data') / f'{SLUG}.csv'
BASE_URL = 'https://www.librariesni.org.uk/libraries/mobile-libraries/'
CAL_JS_URL = 'https://www.librariesni.org.uk/Scripts/cal.js'
HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
# Fermanagh's page now only points to the Tyrone Mobile, so its empty timetable is expected.
EXPECTED_EMPTY = {'fermanagh-mobile'}

# (page, location, time as printed) -> corrected time. The page twice prints "12:30am" (half past
# midnight) where it means 12:30pm: Lettershandoney Estate would end at 12:30am after an 11:35am start,
# and Glebe Manor would start at 12:30am for a 1:00pm end (the vans run in daytime).
SOURCE_CORRECTIONS = {
    ('north-west-mobile', 'Lettershandoney Estate', '11:35am - 12:30am'): '11:35am - 12:30pm',
    ('bangor-and-lisburn-mobile', 'Glebe Manor, Anahilt', '12:30am - 1:00pm'): '12:30pm - 1:00pm',
}

MOBILES = [
    ('Armagh Mobile', 'armagh-mobile'),
    ('Ballymena Mobile', 'ballymena-mobile'),
    ('Bangor and Lisburn Mobile', 'bangor-and-lisburn-mobile'),
    ('Belfast Mobile', 'belfast-mobile'),
    ('Carrickfergus Mobile', 'carrickfergus-mobile'),
    ('Causeway Mobile', 'causeway-mobile'),
    ('Cross Border Mobile', 'cross-border-mobile'),
    ('Craigavon Mobile', 'craigavon-mobile'),
    ('Dungannon Mobile', 'dungannon-mobile'),
    ('Down Mobile', 'down-mobile'),
    ('Fermanagh Mobile', 'fermanagh-mobile'),
    ('North West Mobile', 'north-west-mobile'),
    ('Newry Mobile', 'newry-mobile'),
    ('Tyrone Mobile', 'tyrone-mobile')
]

WEEK_HEADER_RE = re.compile(r'^WEEK\s*(\d)\b', re.IGNORECASE)
DAY_HEADER_RE = re.compile(r'^(MONDAY|TUESDAY|WEDNESDAY|THURSDAY|FRIDAY|SATURDAY|SUNDAY)\s*-\s*Week\s*(\d)$', re.IGNORECASE)
CLOCK = r'(\d{1,2})(?::(\d{2}))?\s*(am|pm|noon)'
TIME_RANGE_RE = re.compile(CLOCK + r'\s*[-–—]\s*' + CLOCK + '$', re.IGNORECASE)


def fetch_archived(url, filename):
    """Download `url` into the dated raw folder unless already there; return the saved text."""
    path = RAW_DIR / filename
    if not path.exists():
        print(f'Downloading {filename}...')
        r = requests.get(url, headers=HEADERS, timeout=15)
        r.raise_for_status()
        RAW_DIR.mkdir(parents=True, exist_ok=True)
        path.write_bytes(r.content)
        time.sleep(0.3)
    return path.read_text(encoding='utf-8')


def download_raw_html_pages():
    """Download and cache HTML timetable pages for all 14 vehicles, plus cal.js that draws their rota calendar.
    Returns a list of (name, url, filepath) tuples.
    """
    downloaded = []
    for name, slug in MOBILES:
        url = f'{BASE_URL}{slug}/'
        fetch_archived(url, f'{slug}.html')
        downloaded.append((name, url, RAW_DIR / f'{slug}.html'))
    cal_js = fetch_archived(CAL_JS_URL, 'cal.js')
    # The week/interval logic below mirrors cal.js; fail if the site changes how it builds the calendar
    for expected in ('interval: numberOfWeeks', 'byweekday: ["mo"]', 'dtstart: week1Start', 'until: week1End'):
        if expected not in cal_js:
            raise ValueError(f'cal.js no longer contains {expected!r}; check how the rota calendar is built')
    return downloaded


def extract_postcode(cell):
    """Normalised postcode from a table cell, ignoring decoration such as '(NI)'; '' for an empty cell."""
    if not cell:
        return ''
    match = re.search(r'\b([A-Z]{1,2}\d[A-Z\d]?)\s*(\d[A-Z]{2})\b', cell, re.IGNORECASE)
    if not match:
        raise ValueError(f'Unrecognised postcode cell: {cell!r}')
    return normalise_postcode(match.group(1) + match.group(2))


def clean_text(text):
    """Collapse whitespace and drop zero-width spaces the page leaves in cells."""
    text = re.sub(r'[\u200b\u200c\u200d\ufeff]', '', text).replace('\xa0', ' ')
    return re.sub(r'\s+', ' ', text).strip()


def parse_rota_calendar(html):
    """Return (weeks in the cycle, Monday the cycle's Week 1 starts) from the page's events(...) call.

    events("2024-12-09", "2028-01-31", "2024-12-16", "2028-01-31", ...) gives each week's rota start
    (a Monday) and end; cal.js repeats week N every <number of weeks listed> weeks until its end date.
    """
    m = re.search(r'events\(([^)]*)\)', html)
    if not m:
        raise ValueError('No events(...) rota calendar found on the page')
    args = re.findall(r'"([^"]*)"', m.group(1))
    if len(args) != 8:
        raise ValueError(f'Unexpected rota calendar arguments: {args}')
    starts = {}
    for n in range(1, 5):
        start, end = args[2 * n - 2], args[2 * n - 1]
        if start and end:
            starts[n] = date.fromisoformat(start)
    cycle = len(starts)
    if cycle < 2 or sorted(starts) != list(range(1, cycle + 1)):
        raise ValueError(f'Unexpected rota weeks: {sorted(starts)}')
    for n, start in starts.items():
        if start.weekday() != 0 or start != starts[1] + timedelta(weeks=n - 1):
            raise ValueError(f'Week {n} rota start {start} is not week {n - 1} after week 1')
    return cycle, starts[1]


def to_24h(hour, minute, meridian):
    """12-hour clock parts to 'HH:MM' ('noon' is 12:00)."""
    h = int(hour)
    m = int(minute or 0)
    meridian = meridian.lower()
    if meridian == 'noon':
        h = 12
    elif meridian == 'pm' and h != 12:
        h += 12
    elif meridian == 'am' and h == 12:
        h = 0
    return f'{h:02d}:{m:02d}'


def parse_time_range_ampm(time_str):
    """Parse '1:00pm - 1:20pm' / '11:30am - 12 noon' into an (arrival, departure) 'HH:MM' tuple, or None."""
    match = TIME_RANGE_RE.match(time_str)
    if not match:
        return None
    h1, m1, mer1, h2, m2, mer2 = match.groups()
    return to_24h(h1, m1, mer1), to_24h(h2, m2, mer2)


def extract_ni_location(loc_raw):
    """Split a raw location string into (community, stop) using common delimiters."""
    clean = re.sub(r'\s+', ' ', loc_raw).strip()
    if ',' in clean:
        parts = clean.split(',', 1)
        stop = parts[0].strip()
        comm = parts[1].strip()
    elif ' at ' in clean.lower():
        idx = clean.lower().find(' at ')
        comm = clean[:idx].strip()
        stop = clean[idx+4:].strip()
    elif ' near ' in clean.lower():
        idx = clean.lower().find(' near ')
        comm = clean[:idx].strip()
        stop = clean[idx+6:].strip()
    else:
        comm = clean
        stop = clean
    return comm, stop


def parse_mobile_page(mobile_name, url, filepath):
    """Parse the timetable table in filepath into a list of stop dicts (week, day, times, location)."""
    html = filepath.read_text(encoding='utf-8')
    cycle, rota_start = parse_rota_calendar(html)
    frequency = f'FREQ=WEEKLY;INTERVAL={cycle}'
    table = BeautifulSoup(html, 'html.parser').find('table')
    if table is None:
        raise ValueError(f'No timetable table in {filepath.name}')

    stops = []
    weeks_seen = set()
    current_week = None
    current_day = None

    for tr in table.find_all('tr'):
        cells = [clean_text(c.get_text()) for c in tr.find_all(['td', 'th'])]
        if not any(cells):
            continue
        first = cells[0]
        if first.lower() == 'time':
            continue

        week_match = WEEK_HEADER_RE.match(first)
        if week_match:
            current_week = int(week_match.group(1))
            current_day = None
            weeks_seen.add(current_week)
            continue
        day_match = DAY_HEADER_RE.match(first)
        if day_match:
            if int(day_match.group(2)) != current_week:
                raise ValueError(f'{filepath.name}: {first!r} is outside Week {current_week}')
            current_day = day_match.group(1).capitalize()
            continue
        if any(c.lower() == 'no stops' for c in cells):
            continue

        first = SOURCE_CORRECTIONS.get((filepath.stem, cells[1] if len(cells) > 1 else '', first), first)
        times = parse_time_range_ampm(first)
        if times is None or current_week is None or current_day is None:
            raise ValueError(f'{filepath.name}: unrecognised row {cells}')
        arr, dep = times
        if dep < arr or arr < '07:00':
            raise ValueError(f'{filepath.name}: implausible times in {cells}')
        loc_cell = cells[1] if len(cells) > 1 else ''
        if not loc_cell:
            raise ValueError(f'{filepath.name}: stop without a location {cells}')
        pc_cell = extract_postcode(cells[2]) if len(cells) > 2 else ''

        comm, stop_name = extract_ni_location(loc_cell)
        route_name = f'{mobile_name} - Week {current_week} - {current_day}'
        address = f'{stop_name}, {comm}, Northern Ireland'
        if pc_cell:
            address += f', {pc_cell}'

        stops.append({
            'mobile': mobile_name,
            'route': route_name,
            'community': comm,
            'stop': stop_name,
            'address': address,
            'postcode': pc_cell,
            'arrival': arr,
            'departure': dep,
            'day': current_day,
            'frequency': frequency,
            'start': first_visit_date(rota_start.isoformat(), current_day, frequency, route_name),
            'url': url
        })

    if not stops:
        if filepath.stem in EXPECTED_EMPTY:
            return stops
        raise ValueError(f'No stops found in {filepath.name}')
    if weeks_seen != set(range(1, cycle + 1)):
        raise ValueError(f'{filepath.name}: table has weeks {sorted(weeks_seen)} but the rota calendar has {cycle}')
    return stops


def build_rows(raw_stops, geocoder):
    """Geocode each stop and build the output rows."""
    processed_stops = []
    for s in raw_stops:
        comm = s['community']
        stop_name = s['stop']
        pc = s['postcode']
        addr = s['address']

        geo = geocoder.resolve(AUTHORITY_NAME, comm, stop_name, postcode=pc, address=addr)
        geox = geo.get('geox', '')
        geoy = geo.get('geoy', '')
        final_pc = normalise_postcode(geo.get('postcode') or pc)

        processed_stops.append({
            'Local authority': AUTHORITY_NAME,
            'Local authority code': AUTHORITY_CODE,
            'Mobile name': s['mobile'],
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
            'Frequency': s['frequency'],
            'Start': s['start'],
            'End': '',
            'Exceptions': '',
            'Timetable': s['url']
        })
    return processed_stops


def run():
    """Download HTML timetables, parse and geocode stops, write data/librariesni.csv, and update services.csv."""
    print('=== Starting Libraries NI Mobile Library Ingestion ===')
    files = download_raw_html_pages()
    print(f'Downloaded/verified {len(files)} mobile timetable pages.')

    raw_stops = []
    for mobile_name, url, filepath in files:
        f_stops = parse_mobile_page(mobile_name, url, filepath)
        print(f'{mobile_name}: extracted {len(f_stops)} stops.')
        raw_stops.extend(f_stops)

    print(f'Extracted {len(raw_stops)} total stops from Libraries NI timetables.')

    geocoder = Geocoder()
    processed_stops = build_rows(raw_stops, geocoder)

    geocoder.save_caches()
    print(f'Writing {len(processed_stops)} stops to {DATA_FILE}...')
    create_mobile_library_file('librariesni.csv', processed_stops)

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
                    row['source_format'] = 'HTML'
                    row['last_checked'] = DATE_DIR
                    row['last_updated'] = DATE_DIR
                    row['notes'] = (f'Published timetables: {len(processed_stops)} stop records across 14 route pages. '
                                    "Conflicting Fermanagh notices leave the interim Enniskillen stop's dates and hours unconfirmed; it is omitted.")
                rows.append(row)
        with open(services_path, mode='w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    print('Libraries NI ingestion completed successfully.')


if __name__ == '__main__':
    run()
