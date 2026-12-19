"""
Highland Council (High Life Highland) Mobile Library Ingestion Script.
Downloads all 7 live 2026 timetable pages (HTML), parses stops across all routes,
resolves coordinates, validates against Frictionless Schema, and updates services.csv.
"""

from _common import parse_time_range
import os
import re
import csv
import io
import time
import requests
from datetime import date, timedelta
from pathlib import Path
from bs4 import BeautifulSoup
from urllib.parse import urljoin

from _common import create_mobile_library_file, parse_time_range
from geocoder import Geocoder
from start_dates import WEEKDAYS, first_visit_date

AUTHORITY_NAME = 'Highland'
AUTHORITY_CODE = 'S12000017'
SLUG = 'highland'
DATE_DIR = date.today().isoformat()
RAW_DIR = Path('raw') / SLUG / DATE_DIR
DATA_FILE = Path('data') / f'{SLUG}.csv'
BASE_URL = 'https://www.highlifehighland.com/libraries/mobile-libraries/'
HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}

# Home visits are private and a "Comm Box" has no published location: publish the slot, not a made-up place
HOME_VISIT_RE = re.compile(r'house call|^hc\s*\d', re.IGNORECASE)
NO_LOCATION_RE = re.compile(r'^comm box$', re.IGNORECASE)

FREQUENCY = 'FREQ=WEEKLY;INTERVAL=3'
MONTHS = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec']
# Each timetable is preceded by its visit dates, e.g. "Mondays: 12th Jan; 2nd Feb; ..." or "Week Beginning: 05 Jan, 26 Jan, ..."
DATE_RE = re.compile(r'\b(\d{1,2})(?:st|nd|rd|th)?[\s\u00a0\u00c2]*(' + '|'.join(MONTHS) + r')[a-z]*', re.IGNORECASE)
DAY_RE = re.compile(r'(mon|tues|wednes|thur?s?|fri|satur|sun)day', re.IGNORECASE)
YEAR_RE = re.compile(r'\b(20\d\d)\b')
WEEK_BEGINNING_RE = re.compile(r'weeks?\s+(?:beginning|commencing)', re.IGNORECASE)

TIMETABLE_PAGES = [
    ('Brora Mobile', 'https://www.highlifehighland.com/libraries/mobile-libraries/brora-mobile-library/brora-mobile-library-timetable'),
    ('Dingwall & Moray Firth Mobile', 'https://www.highlifehighland.com/libraries/mobile-libraries/dingwall-moray-firth-mobile-library/dingwall-and-moray-firth-mobile-timetable'),
    ('Far North Mobile', 'https://www.highlifehighland.com/libraries/mobile-libraries/far-north-mobile-library/farn-north-mobile-library-timetable'),
    ('Fort William Mobile', 'https://www.highlifehighland.com/libraries/mobile-libraries/fort-william-mobile-library/fort-william-mobile-library-timetable'),
    ('Invergordon & Black Isle Mobile', 'https://www.highlifehighland.com/libraries/mobile-libraries/invergordon-and-black-isle-mobile-library/invergordon-mobile-library-timetable'),
    ('Skye & Lochalsh Mobile', 'https://www.highlifehighland.com/libraries/mobile-libraries/skye-and-lochalsh-mobile-library/skye-and-lochalsh-mobile-library-timetable'),
    ('West Ross Mobile', 'https://www.highlifehighland.com/libraries/mobile-libraries/west-ross-mobile-library/west-ross-mobile-library-timetable')
]


def download_raw_pages():
    """Download and cache the 7 High Life Highland HTML timetable pages if missing locally."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    downloaded = []
    for mobile_name, url in TIMETABLE_PAGES:
        filename = url.strip('/').split('/')[-1] + '.html'
        filepath = RAW_DIR / filename
        if not filepath.exists():
            print(f'Downloading {filename}...')
            r = requests.get(url, headers=HEADERS, timeout=20)
            r.raise_for_status()
            filepath.write_text(r.text, encoding='utf-8')
            time.sleep(0.3)
        downloaded.append((mobile_name, url, filepath))
    return downloaded




def extract_community_and_stop(stop_raw):
    """Clean stop text and extract community and stop name."""
    clean = re.sub(r'[\*\^]', '', stop_raw).strip()
    # Fix mojibake UTF-8 en-dash misdecoded as Latin-1/Windows-1252
    clean = clean.replace('â\x80\x93', ' - ').replace('â\x80\x99', "'").replace('Â', '').replace('–', '-').replace('—', '-')
    clean = re.sub(r'\s+', ' ', clean).strip()

    if ',' in clean:
        parts = clean.split(',', 1)
        comm = parts[0].strip()
        stop = parts[1].strip()
    elif ' - ' in clean:
        parts = clean.split(' - ', 1)
        comm = parts[0].strip()
        stop = parts[1].strip()
    else:
        comm = clean
        stop = clean
    return comm, stop


def parse_visit_dates(text):
    """Return the dates listed in a visit date paragraph, skipping garbled entries like '06th00 Aug'."""
    year = YEAR_RE.findall(text)
    dates = []
    for m in DATE_RE.finditer(text):
        try:
            dates.append(date(int(year[-1]), MONTHS.index(m.group(2).lower()) + 1, int(m.group(1))))
        except (IndexError, ValueError):
            continue
    return dates


def first_listed_visit(prev_elements, day):
    """First visit date (ISO) from the nearest preceding visit date list, for a table visited on day."""
    lists = []
    for el in prev_elements:
        txt = el.get_text(' ', strip=True)
        dates = parse_visit_dates(txt)
        if len(dates) >= 3:
            lists.append((txt, dates))
            if len(lists) == 2:
                break
    if not lists:
        raise ValueError(f'No visit dates found for {day} table')
    txt, dates = lists[0]
    if WEEK_BEGINNING_RE.search(txt):
        return first_visit_date(dates[0].isoformat(), day, FREQUENCY)
    for d in dates:
        if WEEKDAYS[d.weekday()] == day:
            return d.isoformat()
    # A list dated on the wrong weekday (a typo on the page): use the week of the list before it
    if len(lists) == 2:
        previous = lists[1][1][0]
        return first_visit_date((previous - timedelta(days=previous.weekday())).isoformat(), day, FREQUENCY)
    raise ValueError(f'No {day} in visit dates: {txt}')


def parse_page(mobile_name, url, filepath):
    """Parse timetable HTML tables in filepath into a list of stop dictionaries for mobile_name."""
    html = filepath.read_text(encoding='utf-8')
    soup = BeautifulSoup(html, 'html.parser')

    stops = []
    tables = soup.find_all('table')

    for t_idx, tbl in enumerate(tables):
        # Look for details/summary container first for the official route name
        details = tbl.find_parent('details')
        route_title = None
        if details:
            summary = details.find('summary')
            if summary:
                s_txt = summary.get_text(strip=True)
                s_txt = s_txt.replace('â\x80\x93', ' - ').replace('–', ' - ').replace('—', ' - ').replace('Â', '')
                s_txt = re.sub(r'\s+', ' ', s_txt).strip()
                if s_txt:
                    route_title = f"{mobile_name} - {s_txt}"

        # Look backwards for preceding headings or paragraphs to find route and day
        prev_elements = tbl.find_all_previous(['h2', 'h3', 'h4', 'p'])
        if not route_title:
            route_title = f"{mobile_name} Route {t_idx+1}"
            for el in prev_elements[:6]:
                txt = el.get_text(strip=True)
                if 'route' in txt.lower() and 'route includes' not in txt.lower():
                    clean_txt = re.sub(r'Mondays?:.*', '', txt, flags=re.I).strip()
                    clean_txt = clean_txt.replace('â\x80\x93', ' - ').replace('Â', '')
                    route_title = f"{mobile_name} - {clean_txt}"
                    break

        day = 'Monday'
        for el in prev_elements[:6]:
            m_day = DAY_RE.search(el.get_text(strip=True))
            if m_day:
                day = next(d for d in WEEKDAYS if d.lower().startswith(m_day.group(1).lower()[:3]))
                break

        rows = tbl.find_all('tr')
        for tr in rows:
            cols = [c.get_text(strip=True) for c in tr.find_all(['td', 'th'])]
            if len(cols) < 2:
                continue

            stop_raw = cols[0]
            time_raw = cols[1]

            # Filter out header rows and calling at / notes rows
            if 'stop' in stop_raw.lower() or 'calling at' in stop_raw.lower() or 'route includes' in stop_raw.lower():
                continue

            arr, dep = parse_time_range(time_raw)
            if not arr and not dep:
                continue

            comm, stop_name = extract_community_and_stop(stop_raw)

            stops.append({
                'mobile': mobile_name,
                'route': route_title,
                'community': comm,
                'stop': stop_name,
                'address': f"{stop_name}, {comm}, Highland",
                'arrival': arr,
                'departure': dep,
                'day': day,
                'start': first_listed_visit(prev_elements, day),
                'url': url
            })

    return stops


def run():
    """Download Highland timetable pages, parse and geocode stops, write data/highland.csv, and update services.csv."""
    print('=== Starting Highland Mobile Library Ingestion ===')
    pages = download_raw_pages()
    print(f'Downloaded/verified {len(pages)} Highland timetable pages.')

    raw_stops = []
    for mobile_name, url, filepath in pages:
        f_stops = parse_page(mobile_name, url, filepath)
        print(f'{mobile_name}: extracted {len(f_stops)} stops.')
        raw_stops.extend(f_stops)

    print(f'Extracted {len(raw_stops)} total stops from Highland timetables.')

    geocoder = Geocoder()
    processed_stops = []

    for s in raw_stops:
        comm = s['community']
        stop_name = s['stop']
        addr = s['address']

        is_home_visit = bool(HOME_VISIT_RE.search(stop_name))
        if is_home_visit or NO_LOCATION_RE.match(stop_name):
            geo = {}
        else:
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
            'Type': 'Private' if is_home_visit else 'Public',
            'Arrival': s['arrival'],
            'Departure': s['departure'],
            'Frequency': FREQUENCY,
            'Start': s['start'],
            'End': '',
            'Exceptions': '',
            'Timetable': s['url']
        })

    geocoder.save_caches()
    print(f'Writing {len(processed_stops)} stops to {DATA_FILE}...')
    create_mobile_library_file('highland.csv', processed_stops)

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
                    row['last_checked'] = '2026-11-18'
                    row['last_updated'] = '2026-11-18'
                    row['notes'] = f'Verified 2026 routes: {len(processed_stops)} stops across 7 mobile library vehicles.'
                rows.append(row)
        with open(services_path, mode='w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    print('Highland ingestion completed successfully.')


if __name__ == '__main__':
    run()
