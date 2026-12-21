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
import math
import time
import requests
from collections import defaultdict
from datetime import date, time as clock_time, timedelta
from pathlib import Path
from bs4 import BeautifulSoup
from urllib.parse import urljoin

from _common import parse_time_range, update_service
from audit_plausibility import haversine_km
from combine import coordinate_provenance, determine_accuracy
from geocoder import Geocoder, normalise_key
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
HOME_VISIT_RE = re.compile(r'house call|housebound|\bh\s*/\s*b\b|^hc\s*\d', re.IGNORECASE)
NO_LOCATION_RE = re.compile(r'^comm box$', re.IGNORECASE)
NAMED_FEATURE_RE = re.compile(
    r'\b(?:school|nursery|hall|hotel|inn|church|library|shop|surgery|centre|center|'
    r'distillery|museum)\b', re.IGNORECASE)
COMMUNITY_SUFFIX_RE = re.compile(
    r'(.+?)[\s-]+(?:community centre stop|community centre|village hall|primary school|'
    r'church of scotland|medical centre|primary|school|schools|nursery|library|hospital|'
    r'village|hall|car park|shop|pier|docks|garage|motel|cottage|bungalows|sheds|'
    r'gatehouse|road end|kirk road|road|junction|bay|no\.?\s*\d+|stop\s*\d*|\d+|m/r)', re.IGNORECASE)
GENERIC_PLACE_RE = re.compile(r'^(?:quarry|lochside|the square|post office|school|park road)$', re.IGNORECASE)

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


def community_candidate(community, stop):
    if community.casefold() != stop.casefold():
        return community
    match = COMMUNITY_SUFFIX_RE.fullmatch(community)
    if match and len(match.group(1).strip()) >= 4:
        return match.group(1).strip()
    return community


def lookup_community(geocoder, community, stop, place_matches):
    """Find a named community within a stop label for an approximate lookup."""
    candidate = community_candidate(community, stop)
    if candidate != community and candidate.casefold() != AUTHORITY_NAME.casefold():
        if candidate not in place_matches:
            place_matches[candidate] = bool(geocoder._lookup_place(
                candidate, AUTHORITY_NAME, strict_authority=True)
                or len(geocoder._lookup_osm_places(candidate, AUTHORITY_NAME)) == 1)
        if place_matches[candidate]:
            return candidate
    return community


def select_route_place(places, anchors):
    """Choose an ambiguous named place only when nearby route stops distinguish it."""
    if len(places) == 1:
        return places[0]
    if not places:
        return None
    scores = [sum(haversine_km(place['geox'], place['geoy'], *point) <= 20 for point in anchors)
              for place in places]
    best = max(scores)
    if best >= 2 and scores.count(best) == 1 and sum(score > 0 for score in scores) == 1:
        return places[scores.index(best)]
    return None


def resolve_route_places(geocoder, stops, sources, issues):
    """Check settlement names against route context before recording their coordinates."""
    routes = defaultdict(set)
    for stop in stops:
        if stop['GeoX'] != '' and stop['GeoY'] != '':
            routes[(stop['Mobile name'], stop['Route'])].add(
                (float(stop['GeoX']), float(stop['GeoY'])))

    proposals = {}
    identities = defaultdict(set)
    for index, (stop, source) in enumerate(zip(stops, sources, strict=True)):
        if (stop['Type'] == 'Private' or NO_LOCATION_RE.match(stop['Stop'])
                or source in ('manual_override', 'council_gis', 'ref_cache:council_gis')
                or source.removeprefix('ref_cache:') not in ('none', 'place_api', 'osm_settlement', 'osm_area')):
            continue
        name = community_candidate(stop['Community'], stop['Stop'])
        places = geocoder._lookup_osm_places(name, AUTHORITY_NAME)
        point = ((float(stop['GeoX']), float(stop['GeoY']))
                 if stop['GeoX'] != '' and stop['GeoY'] != '' else None)
        anchors = routes[(stop['Mobile name'], stop['Route'])] - ({point} if point else set())
        selected = select_route_place(places, anchors)
        generic = bool(GENERIC_PLACE_RE.fullmatch(name.strip()))
        if generic and selected and sum(
                haversine_km(selected['geox'], selected['geoy'], *anchor) <= 20 for anchor in anchors) < 2:
            selected = None
        if generic or len(places) > 1:
            proposals[index] = selected
        elif not point and selected:
            proposals[index] = selected
        else:
            continue
        key = (normalise_key(stop['Community']), normalise_key(stop['Stop']))
        if selected:
            identities[key].add((selected['geox'], selected['geoy']))

    for index, stop in enumerate(stops):
        if index not in proposals and stop['GeoX'] != '' and stop['GeoY'] != '':
            key = (normalise_key(stop['Community']), normalise_key(stop['Stop']))
            identities[key].add((float(stop['GeoX']), float(stop['GeoY'])))

    for index, place in proposals.items():
        stop = stops[index]
        key = (normalise_key(stop['Community']), normalise_key(stop['Stop']))
        if len(identities[key]) > 1:
            place = None
        if place is None:
            stop['GeoX'] = stop['GeoY'] = stop['Postcode'] = ''
            sources[index] = 'none'
            issues.append(f"{stop['Mobile name']} / {stop['Stop']}: ambiguous place name requires review.")
            continue
        geocoder.remember_stop(AUTHORITY_NAME, stop['Community'], stop['Stop'],
                               place['geox'], place['geoy'], source=place['source'],
                               source_url=place['source_url'], accuracy='community',
                               estimated_radius_m=(max(10000, place.get('estimated_radius_m', 1000)) if normalise_key(
                                   community_candidate(stop['Community'], stop['Stop']))
                                   != normalise_key(stop['Stop']) else place.get('estimated_radius_m', 1000)))
        stop['GeoX'], stop['GeoY'], stop['Postcode'] = place['geox'], place['geoy'], ''
        sources[index] = place['source']


def resolve_nearby_route_stops(geocoder, stops, sources, issues):
    """Estimate otherwise unlocated stops from a nearby, sourced stop on the same timetable."""
    groups = defaultdict(list)
    identities = defaultdict(set)
    existing_identities = set()
    for index, stop in enumerate(stops):
        key = (normalise_key(stop['Community']), normalise_key(stop['Stop']))
        if stop['GeoX'] != '' and stop['GeoY'] != '':
            identities[key].add((float(stop['GeoX']), float(stop['GeoY'])))
            existing_identities.add(key)
        if (stop['Type'] != 'Public' or (stop['Arrival'], stop['Departure']) == ('09:00', '17:00')):
            continue
        group = tuple(stop[field] for field in ('Mobile name', 'Route', 'Day', 'Frequency', 'Start', 'End',
                                                'Exceptions'))
        if stop['GeoX'] != '' and stop['GeoY'] != '':
            row = {**stop, 'GeoX': str(stop['GeoX']), 'GeoY': str(stop['GeoY'])}
            method, reference = coordinate_provenance(row, geocoder.manual_pins, geocoder.reference_stops)
            if reference and method not in ('source_review_pending', 'community_reference'):
                radius = determine_accuracy(row, geocoder.manual_pins, geocoder.reference_stops)[2]
                groups[group].append((index, stop, reference, radius))

    def minutes(value):
        parsed = clock_time.fromisoformat(value)
        return parsed.hour * 60 + parsed.minute + parsed.second / 60

    proposals = {}
    for index, stop in enumerate(stops):
        if (stop['Type'] != 'Public' or stop['GeoX'] != '' or stop['GeoY'] != ''
                or NO_LOCATION_RE.match(stop['Stop'])
                or (stop['Arrival'], stop['Departure']) == ('09:00', '17:00')):
            continue
        group = tuple(stop[field] for field in ('Mobile name', 'Route', 'Day', 'Frequency', 'Start', 'End',
                                                'Exceptions'))
        possible = []
        for _, anchor, reference, radius in groups[group]:
            gap = max(minutes(stop['Arrival']) - minutes(anchor['Departure']),
                      minutes(anchor['Arrival']) - minutes(stop['Departure']))
            if 0 <= gap <= 15:
                estimate = max(10000, math.ceil(radius + 160000 * gap / 60))
                possible.append((estimate, gap, anchor, reference))
        if not possible:
            continue
        estimate, _, anchor, reference = min(possible, key=lambda item: (item[0], item[1]))
        point = (float(anchor['GeoX']), float(anchor['GeoY']))
        key = (normalise_key(stop['Community']), normalise_key(stop['Stop']))
        if key in existing_identities:
            continue
        identities[key].add(point)
        proposals[index] = (key, point, estimate, anchor, reference)

    radii = {}
    for key, _, estimate, _, _ in proposals.values():
        radii[key] = max(radii.get(key, 0), estimate)
    for index, (key, point, estimate, anchor, reference) in proposals.items():
        stop = stops[index]
        if len(identities[key]) != 1:
            issues.append(f"{stop['Mobile name']} / {stop['Stop']}: nearby route locations conflict.")
            continue
        geocoder.remember_stop(AUTHORITY_NAME, stop['Community'], stop['Stop'], *point,
                               source='community_reference', source_url=reference,
                               accuracy='community', estimated_radius_m=radii[key])
        reference_key = '::'.join(normalise_key(value)
                                  for value in (AUTHORITY_NAME, stop['Community'], stop['Stop']))
        geocoder.reference_stops[reference_key]['notes'] = (
            f"Approximate location from nearby timetable stop {anchor['Community']} / {anchor['Stop']}; "
            f"route timings: {stop['Timetable']}")
        stop['GeoX'], stop['GeoY'], sources[index] = *point, 'community_reference'


def require_route_location_review(stops, sources):
    """Flag locations inconsistent with both neighbouring published stop times."""
    routes = defaultdict(list)
    for index, stop in enumerate(stops):
        if (stop['Type'] == 'Public' and stop['GeoX'] != '' and stop['GeoY'] != ''
                and (stop['Arrival'], stop['Departure']) != ('09:00', '17:00')):
            routes[(stop['Mobile name'], stop['Route'])].append((index, stop))
    issues = []
    for route in routes.values():
        route.sort(key=lambda item: item[1]['Arrival'])
        for (index, stop), (_, previous), (_, following) in zip(route[1:-1], route, route[2:]):
            if sources[index] in ('manual_override', 'council_gis', 'ref_cache:council_gis'):
                continue
            def impossible(first, second):
                departure = clock_time.fromisoformat(first['Departure'])
                arrival = clock_time.fromisoformat(second['Arrival'])
                gap = ((arrival.hour * 60 + arrival.minute) - (departure.hour * 60 + departure.minute))
                distance = haversine_km(float(first['GeoX']), float(first['GeoY']),
                                        float(second['GeoX']), float(second['GeoY']))
                return gap >= 0 and distance > 50 and distance > 20 + 160 * gap / 60
            if impossible(previous, stop) and impossible(stop, following):
                issues.append(f"{stop['Mobile name']} / {stop['Route']} / {stop['Stop']}")
    if issues:
        raise ValueError('Highland locations inconsistent with neighbouring stop times '
                         'require review: ' + '; '.join(dict.fromkeys(issues)))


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
    processed_stops = []
    location_sources = []
    place_matches = {}

    for s in raw_stops:
        comm = s['community']
        stop_name = s['stop']
        addr = s['address']

        is_home_visit = bool(HOME_VISIT_RE.search(stop_name))
        if is_home_visit or NO_LOCATION_RE.match(stop_name) or s.get('private'):
            geo = {}
        else:
            place = lookup_community(geocoder, comm, stop_name, place_matches)
            geo = geocoder.resolve(AUTHORITY_NAME, comm, stop_name, address=addr,
                                   lookup_community=place,
                                   strict_authority=True,
                                   area_only=bool(s.get('dynamic')) or (
                                       comm.casefold() == stop_name.casefold()
                                       and place.casefold() == stop_name.casefold()
                                       and not NAMED_FEATURE_RE.search(stop_name)))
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
        location_sources.append(geo.get('source', 'none'))

    resolve_route_places(geocoder, processed_stops, location_sources, issues)
    require_route_location_review(processed_stops, location_sources)
    resolve_nearby_route_stops(geocoder, processed_stops, location_sources, issues)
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
