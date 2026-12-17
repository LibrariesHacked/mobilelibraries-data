"""
Nottinghamshire County Council (Inspire Culture) Mobile Library Ingestion Script.
Downloads all live timetables (DOCX & PDF), parses stops,
resolves coordinates, validates against Frictionless Schema, and updates services.csv.

Every timetable prints the real visit dates above its stop table, so `start` is the
earliest of those dates that falls on the route's day (no nominal reference date).
"""

import csv
import re
import time
import zipfile
from datetime import date
from pathlib import Path
from urllib.parse import urljoin

import pdfplumber
import requests
from bs4 import BeautifulSoup

from _common import create_mobile_library_file, normalise_postcode
from geocoder import Geocoder

AUTHORITY_NAME = 'Nottinghamshire'
AUTHORITY_CODE = 'E10000024'
SLUG = 'nottinghamshire'
DATE_DIR = '2026-12-17'
RAW_ROOT = Path('raw') / SLUG
RAW_DIR = RAW_ROOT / DATE_DIR
DATA_FILE = Path('data') / f'{SLUG}.csv'
BASE_URL = 'https://www.inspireculture.org.uk/reading-information/libraries/mobile-libraries/'
HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}

WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
WEEKDAY_RE = re.compile(r'\b(' + '|'.join(WEEKDAYS) + ')', re.IGNORECASE)
POSTCODE_RE = r'[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}'
# The lookahead is case-sensitive so a month glued to the next word ("AprilClosed") still matches
MONTH_PATTERN = (r'(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|'
                 r'Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)(?-i:(?![a-z]))')
MONTH_NUMBERS = {m: i for i, m in enumerate(
    ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'], 1)}
# West timetables write "14th Jan" (and typos like "24h Nov"); East and North ones write "Jan 14th"
DAY_FIRST_DATE = re.compile(
    r'(?<!\d)(\d{1,2})(?!\d)\s*(?:st|nd|rd|th|h)?\s*' + MONTH_PATTERN + r'(?:\s*(20\d\d))?', re.IGNORECASE)
MONTH_FIRST_DATE = re.compile(
    MONTH_PATTERN + r'\.?\s*(\d{1,2})(?!\d)\s*(?:st|nd|rd|th)?(?:\s+(20\d\d))?', re.IGNORECASE)

# Single-stop timetables: the page gives the stop in prose rather than a table
SPECIAL_STOPS = {
    'gotham': {
        'route': 'West Mobile - Gotham',
        'mobile': 'West Mobile',
        'community': 'Gotham',
        'stop': 'Opposite the Sun Inn, The Square',
        'address': 'The Square, Gotham, Nottinghamshire, NG11 0HX',
        'postcode': 'NG11 0HX',
    },
    'tuxford': {
        'route': 'West / North Mobile - Tuxford',
        'mobile': 'West Mobile',
        'community': 'Tuxford',
        'stop': 'Sun Inn car park, 1 Newcastle Street',
        'address': '1 Newcastle Street, Tuxford, Newark, NG22 0LN',
        'postcode': 'NG22 0LN',
    },
}


def extract_postcode(text):
    """Extract and normalise the first UK postcode found in text, or return ''."""
    match = re.search(f'({POSTCODE_RE})', text, re.IGNORECASE)
    if match:
        return normalise_postcode(match.group(1))
    return ''


def archived_file(filename):
    """Path of `filename` in any dated archive under raw/nottinghamshire/ (newest first), or None."""
    if not RAW_ROOT.exists():
        return None
    for folder in sorted((p for p in RAW_ROOT.iterdir() if p.is_dir()), reverse=True):
        if (folder / filename).exists():
            return folder / filename
    return None


def fetch_index_page(page):
    """HTML of one page of the timetable listing, archived in the current dated folder."""
    path = RAW_DIR / f'index_p{page}.html'
    if not path.exists():
        r = requests.get(f'{BASE_URL}?p={page}', headers=HEADERS, timeout=15)
        r.raise_for_status()
        RAW_DIR.mkdir(parents=True, exist_ok=True)
        path.write_bytes(r.content)
    return path.read_text(encoding='utf-8', errors='replace')


def discover_route_files():
    """Discover all route files across paginated pages on Inspire Culture."""
    all_files = []
    page = 1
    while True:
        url = f'{BASE_URL}?p={page}'
        soup = BeautifulSoup(fetch_index_page(page), 'html.parser')
        files_on_page = []
        for a in soup.find_all('a', href=True):
            href = a['href']
            if any(ext in href.lower() for ext in ['.docx', '.pdf', '.doc']):
                full = urljoin(url, href)
                files_on_page.append((a.text.strip().replace('\n', ' '), full))
        if not files_on_page:
            break
        all_files.extend(files_on_page)
        next_btn = soup.find('a', href=f'?p={page+1}')
        if not next_btn:
            break
        page += 1

    seen = set()
    dedup = []
    for title, link in all_files:
        if link not in seen:
            seen.add(link)
            dedup.append((title, link))
    return dedup


def download_raw_files(file_list):
    """Return local paths for all route files, downloading any not yet archived into raw/nottinghamshire/<date>/."""
    downloaded = []
    for title, link in file_list:
        filename = link.split('/')[-1]
        filepath = archived_file(filename)
        if filepath is None:
            filepath = RAW_DIR / filename
            RAW_DIR.mkdir(parents=True, exist_ok=True)
            print(f'Downloading {filename}...')
            r = requests.get(link, headers=HEADERS, timeout=20)
            r.raise_for_status()
            filepath.write_bytes(r.content)
            time.sleep(0.3)
        downloaded.append((title, link, filepath))
    return downloaded


def parse_time_str(time_str):
    """Parse time string like '9.30', '14;05', '13.0', '13..45' to 'HH:MM'."""
    if not time_str:
        return ''
    cleaned = time_str.strip().replace(';', ':')
    cleaned = re.sub(r'[.:]+', ':', cleaned)
    match = re.search(r'(\d{1,2}):(\d{1,2})', cleaned)
    if match:
        h, m_str = int(match.group(1)), match.group(2)
        if len(m_str) == 1:
            # Single-digit decimal minutes like '13.3' mean '13:30'
            m = int(m_str) * 10
        else:
            m = int(m_str)
        if 0 <= h < 24 and 0 <= m < 60:
            return f'{h:02d}:{m:02d}'
    match_h = re.search(r'^\d{1,2}$', cleaned)
    if match_h:
        h = int(cleaned)
        if 0 <= h < 24:
            return f'{h:02d}:00'
    return ''


def to_service_hours(hhmm):
    """The mobiles never run before 07:00, so a time like '2.00' is a 12-hour clock afternoon time."""
    if hhmm and int(hhmm[:2]) < 7:
        return f'{int(hhmm[:2]) + 12:02d}{hhmm[2:]}'
    return hhmm


def add_minutes(hhmm, minutes):
    h, m = map(int, hhmm.split(':'))
    total = (h * 60 + m + minutes) % (24 * 60)
    return f'{total // 60:02d}:{total % 60:02d}'


def stop_times(arrive_raw, depart_raw):
    """Arrival and departure as 'HH:MM'. A missing or inverted bound is inferred as a 20-minute stop."""
    arr = to_service_hours(parse_time_str(arrive_raw))
    dep = to_service_hours(parse_time_str(depart_raw))
    if not arr and not dep:
        raise ValueError(f'No times in {arrive_raw!r}, {depart_raw!r}')
    if arr and not dep:
        dep = add_minutes(arr, 20)
    elif dep and not arr:
        arr = add_minutes(dep, -20)
    elif dep <= arr:
        # e.g. East Route 12 Stanstead Ave prints "13.10" to "13.0"
        dep = add_minutes(arr, 20)
    return arr, dep


def table_rows(tbl):
    """Cell texts of each row of a table, using only a row's own cells.

    Some cells hold a nested table (East Route 1 stop 2); counting its rows would add phantom
    rows. West Route 1 wraps its whole page in a one-cell table, so there the nested rows are the real ones.
    """
    rows = []
    for tr in tbl.find_all('w:tr', recursive=False):
        tcs = tr.find_all('w:tc', recursive=False)
        nested = tcs[0].find_all('w:tbl', recursive=False) if len(tcs) == 1 else []
        if nested:
            for inner in nested:
                rows.extend(table_rows(inner))
        else:
            rows.append([''.join(t.text for t in tc.find_all('w:t')).strip() for tc in tcs])
    return rows


def read_docx(filepath):
    """Return (document text, table rows) for a docx, both in document order."""
    with zipfile.ZipFile(filepath) as z:
        xml = z.read('word/document.xml').decode('utf-8')
    soup = BeautifulSoup(xml, 'xml')
    body = soup.find('w:body')
    text = ' '.join(''.join(t.text for t in p.find_all('w:t')) for p in body.find_all('w:p'))
    rows = []
    for tbl in body.find_all('w:tbl', recursive=False):
        rows.extend(table_rows(tbl))
    return text, rows


def read_pdf(filepath):
    """Return (page text, rows) for a PDF; empty spanning cells are dropped from each row."""
    text = ''
    rows = []
    with pdfplumber.open(filepath) as pdf:
        for page in pdf.pages:
            text += (page.extract_text() or '') + '\n'
            for table in page.extract_tables():
                for row in table:
                    cells = [(c or '').replace('\n', ' ').strip() for c in row]
                    rows.append([c for c in cells if c])
    return text, rows


def listed_dates(text, month_first, day):
    """All dates the timetable lists on `day`, sorted.

    Dates on another weekday are source typos or one-off swaps (e.g. a Thursday for a
    Good Friday) and are ignored.
    """
    text = re.sub(r'Updated\s+\d{1,2}\s+[A-Za-z]+\s+\d{4}', '', text)
    text = re.split(r'Stop\s*No', text, maxsplit=1)[0]
    year_match = re.search(r'\b(20\d\d)\b', text)
    default_year = int(year_match.group(1)) if year_match else 2026
    found = set()
    for m in (MONTH_FIRST_DATE if month_first else DAY_FIRST_DATE).finditer(text):
        if month_first:
            mon, d, y = m.group(1), m.group(2), m.group(3)
        else:
            d, mon, y = m.group(1), m.group(2), m.group(3)
        try:
            visit = date(int(y) if y else default_year, MONTH_NUMBERS[mon[:3].lower()], int(d))
        except ValueError:
            continue
        if visit.weekday() == WEEKDAYS.index(day):
            found.add(visit)
    if not found:
        raise ValueError(f'No {day} dates found in timetable')
    return sorted(found)


def parse_special_timetable(key, text):
    """Single-stop Gotham / Tuxford timetable (one Monday stop, dates listed in prose)."""
    stop = dict(SPECIAL_STOPS[key])
    times = re.search(r'(\d{1,2}[.:]\d{2})\s+to\s+(\d{1,2}[.:]\d{2})', text)
    if not times:
        raise ValueError(f'No opening hours found for {key}')
    stop['arrival'] = parse_time_str(times.group(1))
    stop['departure'] = parse_time_str(times.group(2))
    stop['postcode'] = extract_postcode(text) or stop['postcode']
    day = 'Monday'
    if re.search(r'every\s+second\s+monday', text, re.IGNORECASE):
        stop['frequency'] = 'FREQ=WEEKLY;INTERVAL=2'
    elif re.search(r'every\s+monday', text, re.IGNORECASE):
        stop['frequency'] = 'FREQ=WEEKLY;INTERVAL=1'
    else:
        raise ValueError(f'No frequency found for {key}')
    stop['day'] = day
    stop['start'] = listed_dates(text, False, day)[0].isoformat()
    return [stop]


def parse_timetable(filepath):
    """Extract stop data from a route timetable (docx or pdf)."""
    text, rows = read_docx(filepath) if filepath.suffix.lower() == '.docx' else read_pdf(filepath)

    for key in SPECIAL_STOPS:
        if key in filepath.name.lower():
            return parse_special_timetable(key, text)

    header = re.split(r'Stop\s*No', text, maxsplit=1)[0]
    day_match = re.search(r'\bDay:\s*(' + '|'.join(WEEKDAYS) + ')', header, re.IGNORECASE) or WEEKDAY_RE.search(header)
    if not day_match:
        raise ValueError(f'No day found in {filepath.name}')
    day = day_match.group(1).capitalize()

    mobile_match = re.search(r'Mobile:\s*(East|North|West)', header, re.IGNORECASE) \
        or re.search(r'(West)\s*Mobile', header, re.IGNORECASE)
    if not mobile_match:
        raise ValueError(f'No mobile library name found in {filepath.name}')
    mobile_name = f'{mobile_match.group(1).capitalize()} Mobile'

    # East and North timetables have a "Day: Monday | Mobile: East | ..." header and "Jan 14th" dates
    month_first = bool(re.search(r'\bDay:', header))
    start = listed_dates(header, month_first, day)[0].isoformat()
    frequency = 'FREQ=WEEKLY;INTERVAL=4'

    stops = []
    # West Route 1 also has a one-cell row holding the whole page text, so require several cells
    header_row = next((i for i, row in enumerate(rows) if len(row) >= 4
                       and any('stop' in c.lower() for c in row) and any('arrive' in c.lower() for c in row)), None)
    if header_row is None:
        raise ValueError(f'No stop table found in {filepath.name}')
    for row in rows[header_row + 1:]:
        if not row or not re.fullmatch(r'\d+', row[0].strip()):
            continue  # blank padding and lunch-break rows carry no stop number
        if len(row) != 5:
            raise ValueError(f'Unexpected stop row in {filepath.name}: {row}')
        comm = row[1].strip()
        stop_name = row[2].strip()
        arr, dep = stop_times(row[3], row[4])
        pc = extract_postcode(f'{comm} {stop_name}')
        # Strip embedded UK postcode from the stop name
        clean_stop = re.sub(POSTCODE_RE, '', stop_name).strip()

        stops.append({
            'route': filepath.stem.replace('_', ' '),
            'mobile': mobile_name,
            'community': comm,
            'stop': clean_stop or stop_name,
            'address': f'{clean_stop or stop_name}, {comm}, Nottinghamshire',
            'postcode': pc,
            'arrival': arr,
            'departure': dep,
            'day': day,
            'frequency': frequency,
            'start': start,
        })
    if not stops:
        raise ValueError(f'No stops found in {filepath.name}')
    return stops


def collect_stops(downloaded):
    """Parse every downloaded timetable into raw stop dicts labelled with the website's route name."""
    raw_stops = []
    for title, link, filepath in downloaded:
        if filepath.suffix.lower() not in ('.docx', '.pdf'):
            continue
        file_stops = parse_timetable(filepath)
        nice_route = title.replace('Download the ', '').replace(' timetable', '').strip()
        # Strip file-format/size suffix such as '(PDF, 120KB)' from link text
        nice_route = re.sub(r'\(PDF,.*?\)', '', nice_route).strip()
        for s in file_stops:
            if nice_route:
                s['route'] = nice_route
            s['timetable_url'] = link
        raw_stops.extend(file_stops)
    return raw_stops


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
        final_pc = geo.get('postcode') or pc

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
            'Timetable': s.get('timetable_url', BASE_URL)
        })
    return processed_stops


def run():
    """Harvest Nottinghamshire timetables, geocode stops, and write data/nottinghamshire.csv."""
    print('=== Starting Nottinghamshire Mobile Library Ingestion ===')
    route_files = discover_route_files()
    print(f'Discovered {len(route_files)} route timetable files.')

    downloaded = download_raw_files(route_files)
    print(f'Downloaded/verified {len(downloaded)} local raw files.')

    raw_stops = collect_stops(downloaded)
    print(f'Extracted {len(raw_stops)} total stops from Nottinghamshire timetables.')

    geocoder = Geocoder()
    processed_stops = build_rows(raw_stops, geocoder)

    geocoder.save_caches()
    print(f'Writing {len(processed_stops)} stops to {DATA_FILE}...')
    create_mobile_library_file('nottinghamshire.csv', processed_stops)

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
                    row['source_format'] = 'DOCX/PDF'
                    row['last_checked'] = DATE_DIR
                    row['last_updated'] = DATE_DIR
                    row['notes'] = f'Verified routes: {len(processed_stops)} stops across East, North and West mobiles.'
                rows.append(row)
        with open(services_path, mode='w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    print('Nottinghamshire ingestion completed successfully.')


if __name__ == '__main__':
    run()
