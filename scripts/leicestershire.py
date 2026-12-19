"""
Processes raw Leicestershire mobile library PDF timetables from leicestershire.gov.uk
and produces a standardised CSV (data/leicestershire.csv) adhering to mobile-library-stops.json schema.
"""

import logging
import re
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
import pdfplumber

from _common import create_mobile_library_file
from geocoder import Geocoder

RAW_DIR = Path(__file__).resolve().parent.parent / 'raw' / 'leicestershire'
DATA_DATE = '2026-12-19'
TIMETABLE_YEAR = 2027
TIMETABLE_PDF_DIR = RAW_DIR / DATA_DATE

LOCAL_AUTHORITY = 'Leicestershire'
LOCAL_AUTHORITY_CODE = 'E10000018'
FILES = [
    ('Mobile A', TIMETABLE_PDF_DIR / 'Mobile-Library-A-Timetable-Melton-2027.pdf',
     'https://www.leicestershire.gov.uk/sites/default/files/2026-12/Mobile-Library-A-Timetable-Melton-2027.pdf'),
    ('Mobile B', TIMETABLE_PDF_DIR / 'Mobile-library-B-timetable-Lutterworth-2027.pdf',
     'https://www.leicestershire.gov.uk/sites/default/files/2026-12/Mobile-library-B-timetable-Lutterworth-2027.pdf'),
    ('Mobile C', TIMETABLE_PDF_DIR / 'Mobile-library-C-timetable-Coalville-2027.pdf',
     'https://www.leicestershire.gov.uk/sites/default/files/2026-12/Mobile-library-C-timetable-Coalville-2027.pdf')
]
EXPECTED_ROUTES = {'Mobile A': 11, 'Mobile B': 12, 'Mobile C': 11}

months = {
    'january': 1, 'february': 2, 'march': 3, 'april': 4, 'may': 5, 'june': 6,
    'july': 7, 'august': 8, 'september': 9, 'october': 10, 'november': 11, 'december': 12
}

# Dates can be printed without a space between the ordinal and the month.
date_pattern = re.compile(
    r'(?:(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\s+)?'
    r'(\d{1,2})(?:st|nd|rd|th)?\s*(January|February|March|April|May|June|July|August|September|October|November|December)\b',
    re.IGNORECASE
)


def normalise_time(t_str):
    """Normalise a dot- or colon-separated time string (e.g. '9.30', '14:05') to zero-padded HH:MM."""
    t_str = t_str.strip().replace(' ', '')
    if '.' in t_str:
        h, m = t_str.split('.')
    elif ':' in t_str:
        h, m = t_str.split(':')
    else:
        return t_str
    return f"{int(h):02d}:{int(m):02d}"


def parse_stop_table(table, source):
    """Keep continuation rows whose village is shared with the preceding stop."""
    stops, village = [], ''
    for row in table[1:]:
        cells = [' '.join((cell or '').split()) for cell in row] if row else []
        if not any(cells):
            village = ''
            continue
        if len(cells) < 4 or any(cells[4:]):
            raise ValueError(f'Incomplete stop row in {source}: {cells}')
        village = cells[0] or village
        stop, arrival, departure = cells[1:4]
        if not all((village, stop, arrival, departure)):
            raise ValueError(f'Incomplete stop row in {source}: {cells}')
        stops.append((village, stop, arrival, departure))
    return stops


def parse_visit_runs(text, year, source):
    """Represent precisely the dates listed on a timetable page."""
    _, marker, dates_text = text.partition('following dates')
    if not marker:
        raise ValueError(f'No visit date list in {source}')
    visits = []
    for day, number, month in date_pattern.findall(dates_text):
        visit = date(year, months[month.lower()], int(number))
        if day and visit.strftime('%A').lower() != day.lower():
            logging.warning('%s: %s %s has a conflicting weekday; retaining the listed date',
                            source, day, visit.isoformat())
        visits.append(visit)
    if not visits or len(visits) != len(set(visits)):
        raise ValueError(f'No unique visit dates in {source}')
    runs = []
    for visit in sorted(visits):
        if runs and visit - runs[-1][-1] == timedelta(weeks=3):
            runs[-1].append(visit)
        else:
            runs.append([visit])
    return runs


def visit_rules(runs):
    """Represent each listed weekday exactly, including moved visits and gaps."""
    by_day = defaultdict(set)
    for run in runs:
        for visit in run:
            by_day[visit.strftime('%A')].add(visit)
    for day, visits in sorted(by_day.items()):
        dates = sorted(visits)
        interval = 3 if all((visit - dates[0]).days % 21 == 0 for visit in dates) else 1
        slots = (dates[-1] - dates[0]).days // (7 * interval)
        exceptions = [dates[0] + timedelta(weeks=interval * i) for i in range(slots + 1)
                      if dates[0] + timedelta(weeks=interval * i) not in visits]
        yield day, interval, dates[0], dates[-1], exceptions


def read_timetables(today):
    missing = [str(path) for _, path, _ in FILES if not path.is_file()]
    if missing:
        raise FileNotFoundError(f'Leicestershire timetable PDFs missing: {", ".join(missing)}')
    if today.year > TIMETABLE_YEAR:
        raise ValueError('Leicestershire timetable requires a current-year source review')
    stops = []
    for mobile_name, pdf_path, timetable_url in FILES:
        before = len(stops)
        routes = set()
        with pdfplumber.open(pdf_path) as pdf:
            for page_idx, page in enumerate(pdf.pages):
                if not page.extract_text():
                    raise ValueError(f'No timetable text in {pdf_path}, page {page_idx + 1}')
                for side, bounds in enumerate(((0, 0, page.width / 2, page.height),
                                               (page.width / 2, 0, page.width, page.height))):
                    column = page.crop(bounds)
                    text = column.extract_text()
                    lines = [line.strip() for line in (text or '').split('\n') if line.strip()]
                    if not lines or lines == ['Mobile X – Route X']:
                        continue
                    match = re.search(r'\bRoute\s+(\d+)\b', lines[0])
                    if not match:
                        raise ValueError(f'No route in {pdf_path}, page {page_idx + 1}, column {side + 1}')
                    route_str = f'Route {match.group(1)}'
                    if route_str in routes:
                        raise ValueError(f'Duplicate {mobile_name} {route_str} in {pdf_path}')
                    routes.add(route_str)
                    source = f'{pdf_path}, page {page_idx + 1}, column {side + 1}'
                    runs = parse_visit_runs(text, TIMETABLE_YEAR, source)
                    if max(run[-1] for run in runs) < today:
                        raise ValueError(f'No current or future visit dates in {source}')

                    page_stops = []
                    for table in column.extract_tables():
                        if not table:
                            continue
                        first_row = [str(cell).lower() if cell else '' for cell in table[0]]
                        if any('village' in cell for cell in first_row) or any('stop' in cell for cell in first_row):
                            page_stops.extend(parse_stop_table(table, source))
                    if not page_stops:
                        raise ValueError(f'No stops found in {source}')
                    rules = list(visit_rules(runs))
                    if len(rules) > 1:
                        logging.warning('%s: listed dates include multiple weekdays; review moved visits', source)
                    for village, stop_loc, arr, dep in page_stops:
                        address = f"{stop_loc}, {village}, Leicestershire"
                        for day, interval, start, end, exceptions in rules:
                            stops.append({
                                'Local authority': LOCAL_AUTHORITY,
                                'Local authority code': LOCAL_AUTHORITY_CODE,
                                'Mobile name': mobile_name,
                                'Route': route_str,
                                'Community': village,
                                'Stop': stop_loc,
                                'Address': address,
                                'Day': day,
                                'Type': 'Public',
                                'Arrival': normalise_time(arr),
                                'Departure': normalise_time(dep),
                                'Frequency': f'FREQ=WEEKLY;INTERVAL={interval}',
                                'Start': start.isoformat(),
                                'End': end.isoformat(),
                                'Exceptions': ','.join(visit.isoformat() for visit in exceptions),
                                'Timetable': timetable_url
                            })
        if len(stops) == before:
            raise ValueError(f'No stops found in Leicestershire timetable {pdf_path}')
        expected = {f'Route {number}' for number in range(1, EXPECTED_ROUTES[mobile_name] + 1)}
        if routes != expected:
            raise ValueError(f'{mobile_name} routes differ from the archived timetable: '
                             f'missing {sorted(expected - routes)}, unexpected {sorted(routes - expected)}')
    return stops


def run():
    """Parse all source timetables before resolving locations and writing the dataset."""
    stops_list = read_timetables(date.today())
    geocoder = Geocoder()
    locations = {}
    for stop in stops_list:
        key = (stop['Community'], stop['Stop'], stop['Address'])
        if key not in locations:
            locations[key] = geocoder.resolve(LOCAL_AUTHORITY, key[0], key[1], address=key[2])
        geo = locations[key]
        stop.update({'GeoX': geo.get('geox', ''), 'GeoY': geo.get('geoy', ''),
                     'Postcode': geo.get('postcode', '')})
    print(f"Extracted {len(stops_list)} stops for Leicestershire.")
    geocoder.save_caches()
    create_mobile_library_file('leicestershire.csv', stops_list)


if __name__ == '__main__':
    run()
