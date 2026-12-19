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

from _common import parse_time_range, update_service
from geocoder import Geocoder, normalise_key, valid_uk_coordinates
from start_dates import WEEKDAYS, first_visit_date
import _common as c

AUTHORITY_NAME = 'Highland'
AUTHORITY_CODE = 'S12000017'
SLUG = 'highland'
DATE_DIR = date.today().isoformat()
RAW_DIR = Path('raw') / SLUG / DATE_DIR
DATA_FILE = Path('data') / f'{SLUG}.csv'
BASE_URL = 'https://www.highlifehighland.com/libraries/mobile-libraries/'
HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}

# Home visits are private and a "Comm Box" has no published location: publish the slot, not a made-up place
HOME_VISIT_RE = re.compile(r'house call|housebound|^hc\s*\d', re.IGNORECASE)
NO_LOCATION_RE = re.compile(r'^comm box$', re.IGNORECASE)

FREQUENCY = 'FREQ=WEEKLY;INTERVAL=3'
MONTHS = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec']
# Each timetable is preceded by its visit dates, e.g. "Mondays: 12th Jan; 2nd Feb; ..." or "Week Beginning: 05 Jan, 26 Jan, ..."
DATE_RE = re.compile(r'\b(\d{1,2})\s*(?:st|nd|rd|th)?[\s\u00a0\u00c2]*(' + '|'.join(MONTHS) + r')[a-z]*', re.IGNORECASE)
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
            filepath.write_bytes(r.content)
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


def listed_schedule(prev_elements, day):
    """Return the published three-week schedule and any date discrepancies."""
    for el in prev_elements:
        txt = el.get_text(' ', strip=True)
        dates = parse_visit_dates(txt)
        if len(dates) >= 3:
            break
    else:
        raise ValueError(f'No visit dates found for {day} table')
    issues = []
    if WEEK_BEGINNING_RE.search(txt):
        dates = [date.fromisoformat(first_visit_date(value.isoformat(), day, FREQUENCY)) for value in dates]
    elif all(WEEKDAYS[value.weekday()] != day for value in dates):
        if day != 'Thursday' or any(value.weekday() != 0 for value in dates):
            raise ValueError(f'Conflicting {day} visit dates: {txt}')
        dates = [value + timedelta(days=(WEEKDAYS.index(day) - value.weekday()) % 7) for value in dates]
        issues.append(f'{day}: visit dates inferred from the source-listed week: {txt}')
    else:
        invalid = [value for value in dates if WEEKDAYS[value.weekday()] != day]
        if invalid:
            issues.append(f'{day}: excluded source dates on a different weekday: {invalid}')
        dates = [value for value in dates if WEEKDAYS[value.weekday()] == day]
    dates = sorted(set(dates))
    if not dates or any((value - dates[0]).days % 21 for value in dates):
        raise ValueError(f'Inconsistent three-week Highland schedule: {txt}')
    missing = [dates[0] + timedelta(days=21 * n) for n in range((dates[-1] - dates[0]).days // 21 + 1)
               if dates[0] + timedelta(days=21 * n) not in dates]
    return dates[0].isoformat(), dates[-1].isoformat(), ','.join(d.isoformat() for d in missing), issues


def parse_page(mobile_name, url, filepath, issues=None):
    """Parse timetable HTML tables in filepath into a list of stop dictionaries for mobile_name."""
    html = filepath.read_text(encoding='utf-8')
    soup = BeautifulSoup(html, 'html.parser')

    stops = []
    issues = issues if issues is not None else []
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
            time_raw = cols[1].replace('â\x80\x93', '–').replace('â\x80\x94', '—')

            # Filter out header rows and calling at / notes rows
            if (not stop_raw.strip() and not time_raw.strip()) or (stop_raw.strip().lower() == 'stop'
                    or 'calling at' in stop_raw.lower()
                    or 'route includes' in stop_raw.lower()):
                continue
            if not stop_raw.strip():
                raise ValueError(f'Highland source has a time without a stop: {url}')

            arr, dep = parse_time_range(time_raw)
            if not arr or not dep:
                issues.append(f'{mobile_name} / {stop_raw}: assumed 09:00-17:00; source time {time_raw!r}')
                arr, dep = '09:00', '17:00'

            comm, stop_name = extract_community_and_stop(stop_raw)
            start, end, exceptions, schedule_issues = listed_schedule(prev_elements, day)
            issues.extend(f'{mobile_name} / {route_title}: {issue}' for issue in schedule_issues)

            stops.append({
                'mobile': mobile_name,
                'route': route_title,
                'community': comm,
                'stop': stop_name,
                'address': f"{stop_name}, {comm}, Highland",
                'arrival': arr,
                'departure': dep,
                'day': day,
                'start': start, 'end': end, 'exceptions': exceptions,
                'url': url
            })

    return stops


def parse_untimed_invergordon(url, filepath, issues):
    """Retain the operator's named stops as dynamic visits with assumed hours."""
    soup = BeautifulSoup(filepath.read_text(encoding='utf-8'), 'html.parser')
    stops = []
    for index, table in enumerate(soup.find_all('table'), 1):
        rows = table.find_all('tr')
        if not rows or [cell.get_text(' ', strip=True) for cell in rows[0].find_all(['th', 'td'])] != ['Stop']:
            raise ValueError('Unexpected Invergordon stop table')
        dates = []
        for el in table.find_all_previous(['h2', 'h3', 'h4', 'p']):
            text = el.get_text(' ', strip=True)
            dates = parse_visit_dates(text)
            if len(dates) >= 3:
                break
        if not dates:
            raise ValueError(f'No Invergordon visit dates for route {index}')
        invalid = [d for d in dates if d.weekday() != 1]
        if invalid:
            issues.append(f'Invergordon route {index}: excluded non-Tuesday source dates {invalid}')
        dates = sorted(set(d for d in dates if d.weekday() == 1))
        if not dates:
            raise ValueError(f'No Tuesday dates for Invergordon route {index}')
        names = []
        for row in rows[1:]:
            cells = [cell.get_text(' ', strip=True) for cell in row.find_all(['td', 'th'])]
            if len(cells) != 1 or not cells[0]:
                raise ValueError(f'Invalid Invergordon stop on route {index}')
            if cells[0].lower().startswith('calling at:'):
                match = re.search(r'Including (.+?) primary schools\.', cells[0], re.I)
                if match:
                    places = re.split(r',\s*|\s+and\s+', match.group(1))
                    names.extend(f'{place.strip()} Primary School' for place in places if place.strip())
                continue
            names.append(cells[0])
        for name in names:
            community, stop = extract_community_and_stop(name)
            stops.append({'mobile': 'Invergordon & Black Isle Mobile', 'route': f'Route {index}',
                          'community': community, 'stop': stop, 'address': '',
                          'arrival': '09:00', 'departure': '17:00', 'day': 'Tuesday',
                          **c.exact_weekly_schedule(dates), 'dynamic': True,
                          'private': 'school' in stop.lower(), 'url': url})
    if len(soup.find_all('table')) != 4 or not stops:
        raise ValueError('Invergordon stop tables missing or changed')
    issues.append('Invergordon: all stop hours assumed 09:00-17:00; precise locations are not published.')
    return stops


def previous_locations(path):
    """Keep only unambiguous exact-name matches from the previous snapshot."""
    locations = {}
    with path.open(encoding='utf-8', newline='') as stream:
        for row in csv.DictReader(stream):
            key = tuple(normalise_key(row.get(field, '')) for field in ('mobile_name', 'community', 'stop'))
            try:
                lon, lat = float(row['geox']), float(row['geoy'])
            except ValueError:
                continue
            if not valid_uk_coordinates(lon, lat):
                continue
            locations.setdefault(key, set()).add((lon, lat, row.get('postcode', '')))
    return {key: next(iter(values)) for key, values in locations.items() if len(values) == 1}


def run():
    """Download Highland timetable pages, parse and geocode stops, write data/highland.csv, and update services.csv."""
    print('=== Starting Highland Mobile Library Ingestion ===')
    pages = download_raw_pages()
    print(f'Downloaded/verified {len(pages)} Highland timetable pages.')

    raw_stops, issues = [], []
    for mobile_name, url, filepath in pages:
        if mobile_name == 'Dingwall & Moray Firth Mobile':
            html = filepath.read_text(encoding='utf-8')
            soup = BeautifulSoup(html, 'html.parser')
            headers = [[cell.get_text(' ', strip=True) for cell in table.find('tr').find_all(['th', 'td'])]
                       for table in soup.find_all('table') if table.find('tr')]
            if len(headers) != 4 or any(header != ['Day', 'Route'] for header in headers):
                raise ValueError('Dingwall timetable format changed; review its stop coverage')
            issues.append('Dingwall & Moray Firth: source lists areas but not individual stops or times.')
            continue
        if mobile_name == 'Invergordon & Black Isle Mobile':
            f_stops = parse_untimed_invergordon(url, filepath, issues)
        else:
            f_stops = parse_page(mobile_name, url, filepath, issues)
        print(f'{mobile_name}: extracted {len(f_stops)} stops.')
        if not f_stops:
            raise ValueError(f'Highland timetable contains no readable stops: {url}')
        raw_stops.extend(f_stops)

    print(f'Extracted {len(raw_stops)} total stops from Highland timetables.')

    geocoder = Geocoder()
    previous = previous_locations(DATA_FILE) if DATA_FILE.exists() else {}
    processed_stops = []
    reused_locations = 0

    for s in raw_stops:
        comm = s['community']
        stop_name = s['stop']
        addr = s['address']

        is_home_visit = bool(HOME_VISIT_RE.search(stop_name))
        if is_home_visit or NO_LOCATION_RE.match(stop_name) or s.get('dynamic'):
            geo = {}
        else:
            key = tuple(normalise_key(value) for value in (s['mobile'], comm, stop_name))
            reference = geocoder.reference_stops.get('::'.join(normalise_key(value)
                                                               for value in (AUTHORITY_NAME, comm, stop_name)))
            if key in previous and reference is None:
                lon, lat, postcode = previous[key]
                geo = {'geox': lon, 'geoy': lat, 'postcode': postcode}
                reused_locations += 1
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
            'Type': 'Private' if is_home_visit or s.get('private') else ('Dynamic' if s.get('dynamic') else 'Public'),
            'Arrival': s['arrival'],
            'Departure': s['departure'],
            'Frequency': s.get('frequency', FREQUENCY),
            'Start': s['start'],
            'End': s['end'],
            'Exceptions': s['exceptions'],
            'Timetable': s['url']
        })

    if reused_locations:
        issues.append(f'{reused_locations} exact-name matches retain previous coordinates pending source review.')
    geocoder.save_caches()
    with (RAW_DIR / 'source_issues.csv').open('w', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['source_issue'])
        writer.writerows([[issue] for issue in dict.fromkeys(issues)])
    print(f'Writing {len(processed_stops)} stops to {DATA_FILE}...')
    candidate = c.DATA_OUTPUT / '.highland.candidate.csv'
    try:
        c.write_mobile_library_file(candidate, processed_stops)
        if not c.validate_dataset(candidate):
            raise ValueError('Highland dataset failed schema validation')
        candidate.replace(c.DATA_OUTPUT / 'highland.csv')
    finally:
        candidate.unlink(missing_ok=True)
    update_service(AUTHORITY_CODE, has_mobile_service='Yes', status='Active Verified',
                   source_url=BASE_URL, source_format='HTML',
                   notes='Partial coverage: Dingwall has no published stop list. Some hours are assumed '
                         '09:00-17:00 and conflicting Skye dates are inferred; see source issues. '
                         'Schedules end at their last published 2026 dates.')

    print('Highland ingestion completed successfully.')


if __name__ == '__main__':
    run()
