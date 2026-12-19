"""
Cornwall Council Mobile Library Ingestion Script.
Downloads all live 2026/2027 timetables (DOCX), parses stops for East and West mobile libraries,
resolves coordinates, validates against Frictionless Schema, and updates services.csv.
"""

import os
import re
import csv
import io
import time
import zipfile
import requests
from datetime import date, timedelta
from pathlib import Path
from bs4 import BeautifulSoup
from urllib.parse import urljoin

from _common import create_mobile_library_file
from geocoder import Geocoder

AUTHORITY_NAME = 'Cornwall'
AUTHORITY_CODE = 'E06000052'
SLUG = 'cornwall'
DATE_DIR = date.today().isoformat()
RAW_DIR = Path('raw') / SLUG / DATE_DIR
PAGE_DIR = RAW_DIR
DATA_FILE = Path('data') / f'{SLUG}.csv'
BASE_URL = 'https://www.cornwall.gov.uk/libraries-museums-and-archives/libraries/mobile-library/'
HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}

TIMETABLE_URLS = [
    ('West Mobile - Week 1', 'https://www.cornwall.gov.uk/media/swfbtnis/wk1-july26-jan-27.docx'),
    ('West Mobile - Week 2', 'https://www.cornwall.gov.uk/media/rgplt23w/wk2-july26-jan27.docx'),
    ('East Mobile - Week 3', 'https://www.cornwall.gov.uk/media/1mbhfygc/east_week_3_schedule-nov2026-march-27-003.docx'),
    ('East Mobile - Week 4', 'https://www.cornwall.gov.uk/media/io5omgwj/east-week-4-schedule_nov-26-march-27.docx'),
    ('West Mobile - The Roseland', 'https://www.cornwall.gov.uk/media/tf5kxzgc/roseland-july26-feb27.docx'),
    ('East Mobile - Padstow', 'https://www.cornwall.gov.uk/media/4xmkccwu/padstow-nov-26-mar-27.docx')
]


def download_raw_files():
    """Download each Cornwall DOCX timetable in TIMETABLE_URLS into RAW_DIR if missing and return (label, url, filepath) tuples."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    downloaded = []
    for label, url in TIMETABLE_URLS:
        filename = url.split('/')[-1]
        filepath = RAW_DIR / filename
        if not filepath.exists():
            print(f'Downloading {filename}...')
            r = requests.get(url, headers=HEADERS, timeout=20)
            r.raise_for_status()
            filepath.write_bytes(r.content)
            time.sleep(0.3)
        downloaded.append((label, url, filepath))
    return downloaded


def download_page():
    """Archive the council's mobile library page (it carries notices of stop changes) into PAGE_DIR if missing and return its HTML."""
    PAGE_DIR.mkdir(parents=True, exist_ok=True)
    path = PAGE_DIR / 'mobile-library.html'
    if not path.exists():
        r = requests.get(BASE_URL, headers=HEADERS, timeout=20)
        r.raise_for_status()
        path.write_bytes(r.content)
    return path.read_text(encoding='utf-8')


def validate_timetable_links(page_html):
    """Stop rather than silently scrape an obsolete set of timetables."""
    soup = BeautifulSoup(page_html, 'html.parser')
    links = {
        urljoin(BASE_URL, link['href']): link.get_text(' ', strip=True)
        for link in soup.select('a[href]')
        if link['href'].lower().split('?', 1)[0].endswith('.docx')
    }
    expected = {url for _, url in TIMETABLE_URLS}
    if links.keys() != expected:
        raise ValueError(f'Cornwall timetable links changed: missing {sorted(expected - links.keys())}; '
                         f'new {sorted(links.keys() - expected)}')
    for url, text in links.items():
        years = {2000 + int(year) for year in re.findall(r'(?<!\d)(?:20)?(\d{2})(?!\d)', text)}
        if years != set(TIMETABLE_YEARS):
            raise ValueError(f'Cornwall timetable date range changed or is unclear: {url}: {text!r}')


TIME_RANGE_RE = re.compile(r'^\s*(\d{1,2})[:.]?(\d{2})\s*[-–—]\s*(\d{1,2})[:.]?(\d{2})\s*$')
HEADER_RE = re.compile(r'(Monday|Tuesday|Wednesday|Thursday|Friday)\s*[–—-]\s*(?:Wk|Week)\s*(\d)', re.IGNORECASE)
VISIT_DATE_RE = re.compile(
    r'(\d{1,2})\s*(?:st|nd|rd|th)?\s*(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*', re.IGNORECASE)
NOTE_RE = re.compile(
    r'On (\w+day), Week (\d), the (.+?) stop has changed to (.+?),? at the usual time', re.IGNORECASE)
WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
MONTHS = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec']
# The timetables list visit dates without years but only cover July 2026 - March 2027;
# the year is whichever of these makes the date fall on the table's weekday.
TIMETABLE_YEARS = (2026, 2027)
CYCLE_DAYS = 28

# Typos in the council's timetables that the council has not corrected: (community, stop) -> (community, stop)
SOURCE_CORRECTIONS = {
    ('Mevagissey', 'Main cark'): ('Mevagissey', 'Main car park'),  # "Main cark" is a typo for the car park
}
# Visit dates the council lists that fall outside the 4-weekly cycle: (route label, date)
OFF_CYCLE_VISITS = {
    ('East Mobile - Padstow', '2026-12-21'),  # listed instead of Monday 28 Dec (bank holiday week)
}


def parse_time_range(raw):
    """Parse a time range like '0930 - 0950', '10:00 – 10.35' or '13.55-14:35' into 24-hour (arrival, departure)."""
    m = TIME_RANGE_RE.match(raw)
    if not m:
        return None
    h1, m1, h2, m2 = (int(x) for x in m.groups())
    if not (0 <= h1 < 24 and 0 <= h2 < 24 and m1 < 60 and m2 < 60) or (h2, m2) <= (h1, m1):
        raise ValueError(f'Implausible time range {raw!r}')
    return f'{h1:02d}:{m1:02d}', f'{h2:02d}:{m2:02d}'


def split_location(paragraphs):
    """Split a stop cell into (community, stop); the separator is a dash with whitespace on a side, as in 'St Stephen-in-Brannel- Brannel Rooms'."""
    loc = re.sub(r'\s+', ' ', ' '.join(paragraphs)).strip()
    m = re.search(r'\s+[–—-]\s*|[–—-]\s+|[–—-]$', loc)
    if m:
        comm, stop = loc[:m.start()].strip(), loc[m.end():].strip()
    else:
        comm, stop = loc, ''
    return comm, stop or comm


def parse_visit_dates(text, day, label):
    """Parse the 'Your next <day> visit will be' dates; returns (first visit date, cancelled/skipped dates)."""
    weekday = WEEKDAYS.index(day)
    matches = list(VISIT_DATE_RE.finditer(text))
    visits = []
    for i, m in enumerate(matches):
        d, month = int(m.group(1)), MONTHS.index(m.group(2).lower()) + 1
        years = []
        for y in TIMETABLE_YEARS:
            try:
                if date(y, month, d).weekday() == weekday:
                    years.append(y)
            except ValueError:
                pass
        if not years:
            raise ValueError(f'{label} {day}: listed date {m.group(0)!r} is not a {day} in {TIMETABLE_YEARS}')
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        after = text[m.end():end].strip().lower()
        # A date followed directly by "Cancelled" is not visited; "Cancelled Xmas Eve" without a date is
        # picked up below as a gap in the cycle.
        if after.startswith('cancelled') and not re.search(r'[a-z]', after[len('cancelled'):]):
            continue
        visits.append(date(years[0], month, d))
    if not visits:
        raise ValueError(f'{label} {day}: no visit dates found in {text!r}')
    visits.sort()
    first = visits[0]
    listed = set(visits)
    off_cycle = {v for v in visits if (v - first).days % CYCLE_DAYS}
    unexpected = {v for v in off_cycle if (label, v.isoformat()) not in OFF_CYCLE_VISITS}
    if unexpected:
        raise ValueError(f'{label} {day}: visit dates off the 4-weekly cycle: {sorted(unexpected)}')
    series = [first + timedelta(days=CYCLE_DAYS * k) for k in range((visits[-1] - first).days // CYCLE_DAYS + 1)]
    skipped = sorted(d for d in series if d not in listed)
    if len(re.findall(r'cancel', text, re.IGNORECASE)) > len(skipped):
        raise ValueError(f'{label} {day}: more cancellations in {text!r} than gaps in the cycle')
    return first, skipped


def cell_paragraphs(tc):
    paragraphs = (''.join(t.text for t in p.find_all('w:t')).strip() for p in tc.find_all('w:p'))
    return [re.sub(r'\s+', ' ', p) for p in paragraphs if p]


def parse_file(label, url, filepath):
    """Extract stop dicts from a Cornwall DOCX timetable's tables (including those in text boxes)."""
    stops = []
    with zipfile.ZipFile(filepath) as z:
        xml = z.read('word/document.xml').decode('utf-8')
    soup = BeautifulSoup(xml, 'xml')

    mobile_name = 'West Cornwall Mobile' if 'West' in label else 'East Cornwall Mobile'
    seen_tables = set()

    # Text boxes are stored twice (DrawingML and a VML fallback) and hold a nested table of dates
    for tbl in (t for t in soup.find_all('w:tbl') if not t.find_parent('w:tbl')):
        rows = []
        for tr in tbl.find_all('w:tr', recursive=False):
            cells = [cell_paragraphs(tc) for tc in tr.find_all('w:tc', recursive=False)]
            if any(cells):
                rows.append(cells)
        if not rows:
            continue

        header = HEADER_RE.search(' '.join(' '.join(c) for c in rows[0]))
        if not header:
            raise ValueError(f'{label}: unrecognised table header {rows[0]!r}')
        day, cycle_week = header.group(1).title(), int(header.group(2))

        table_key = (day, str(rows))
        if table_key in seen_tables:
            continue
        seen_tables.add(table_key)

        table_stops, dates_text = [], ''
        for cells in rows[1:]:
            first_text = ' '.join(cells[0])
            if first_text.lower().startswith('your next'):
                dates_text = ' '.join(' '.join(c) for c in cells)
                continue
            times = parse_time_range(' '.join(cells[1])) if len(cells) > 1 else None
            if not times:
                raise ValueError(f'{label} {day}: unrecognised row {cells!r}')
            comm, stop = split_location(cells[0])
            comm, stop = SOURCE_CORRECTIONS.get((comm, stop), (comm, stop))
            table_stops.append((comm, stop, times))

        start, skipped = parse_visit_dates(dates_text, day, label)

        for comm, stop, (arr, dep) in table_stops:
            stops.append({
                'label': label,
                'mobile': mobile_name,
                'route': f"{label} - {day}",
                'community': comm,
                'stop': stop,
                'arrival': arr,
                'departure': dep,
                'day': day,
                'cycle_week': cycle_week,
                'start': start.isoformat(),
                'exceptions': ','.join(d.isoformat() for d in skipped),
                'url': url
            })

    return stops


def parse_stop_changes(page_html):
    """Read the council page's notices of stops that have moved, e.g. 'On Wednesday, Week 3, the Marshgate stop has changed to Otterham and St Juliot Hall'."""
    text = re.sub(r'\s+', ' ', BeautifulSoup(page_html, 'html.parser').get_text(' ', strip=True))
    changes = []
    for day, week, old, new in NOTE_RE.findall(text):
        community, _, stop = new.partition(' and ')
        changes.append({'day': day.title(), 'week': int(week), 'old': old.strip(),
                        'community': community.strip(), 'stop': (stop or community).strip()})
    return changes


def apply_stop_changes(stops, changes):
    """Apply the page's stop changes to the (stale) timetable documents."""
    for change in changes:
        hits = [s for s in stops if s['day'] == change['day'] and s['cycle_week'] == change['week']
                and s['community'].lower().startswith(change['old'].lower())]
        if not hits:
            raise ValueError(f'Stop change not applicable to any timetable stop: {change}')
        for s in hits:
            s['community'], s['stop'] = change['community'], change['stop']
    return stops


def run():
    """Download and parse Cornwall DOCX timetables, geocode stops, write data/cornwall.csv, and update services.csv."""
    print('=== Starting Cornwall Mobile Library Ingestion ===')
    page_html = download_page()
    validate_timetable_links(page_html)
    files = download_raw_files()
    print(f'Downloaded/verified {len(files)} Cornwall timetable files.')

    raw_stops = []
    for label, url, filepath in files:
        f_stops = parse_file(label, url, filepath)
        print(f'{label}: extracted {len(f_stops)} stops.')
        raw_stops.extend(f_stops)

    raw_stops = apply_stop_changes(raw_stops, parse_stop_changes(page_html))

    print(f'Extracted {len(raw_stops)} total stops from Cornwall timetables.')

    geocoder = Geocoder()
    processed_stops = []

    for s in raw_stops:
        comm = s['community']
        stop_name = s['stop']
        addr = f"{stop_name}, {comm}, Cornwall"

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
            'Frequency': 'FREQ=WEEKLY;INTERVAL=4',
            'Start': s['start'],
            'End': '',
            'Exceptions': s['exceptions'],
            'Timetable': s['url']
        })

    geocoder.save_caches()
    print(f'Writing {len(processed_stops)} stops to {DATA_FILE}...')
    create_mobile_library_file('cornwall.csv', processed_stops)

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
                    row['source_format'] = 'DOCX'
                    row['last_checked'] = '2026-11-18'
                    row['last_updated'] = '2026-11-18'
                    row['notes'] = f'Verified 2026/2027 routes: {len(processed_stops)} stops across East and West mobiles.'
                rows.append(row)
        with open(services_path, mode='w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    print('Cornwall ingestion completed successfully.')


if __name__ == '__main__':
    run()
