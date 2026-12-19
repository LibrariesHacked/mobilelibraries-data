"""Ingest North Lincolnshire's council map and popup visit dates."""

import argparse
import csv
import json
import logging
import re
from datetime import date, datetime, timedelta
from pathlib import Path

import requests
from bs4 import BeautifulSoup

from _common import create_mobile_library_file
from geocoder import Geocoder, normalise_key

BASE_TIMETABLE_URL = 'https://www.northlincs.gov.uk/schools-libraries-and-learning/mobile-library-service/'
MAP_URL = 'https://s.northlincs.gov.uk/scripts/northlincs/mobile_library/layers/mobile_libraryosm.js'
CALENDAR_URL = 'https://s.northlincs.gov.uk/scripts/northlincs/mobile_library/index1.js'
RAW_DIR = Path('raw/north_lincolnshire')
AUTHORITY = 'North Lincolnshire'
AUTHORITY_CODE = 'E06000013'


def parse_features(script):
    script = re.sub(r'^\s*//.*$', '', script, flags=re.MULTILINE)
    script, count = re.subn(r'^\s*var\s+library\s*=\s*', '', script, count=1)
    if count != 1:
        raise ValueError('North Lincolnshire map layer has an unexpected format')
    script = re.sub(r',\s*]\s*}\s*;?\s*$', '] }', script)
    data = json.loads(script.strip().rstrip(';'))
    if data.get('type') != 'FeatureCollection' or not isinstance(data.get('features'), list):
        raise ValueError('North Lincolnshire map layer has no feature collection')
    return data['features']


def parse_council_map(script):
    """Return unique, stop-matched coordinates from the council's map layer."""
    matches = {}
    for feature in parse_features(script):
        properties = feature.get('properties') or {}
        key = (normalise_key(properties.get('name')), normalise_key(properties.get('addr')))
        geometry = feature.get('geometry') or {}
        coords = geometry.get('coordinates')
        if all(key) and geometry.get('type') == 'Point' and isinstance(coords, list) and len(coords) >= 2:
            matches.setdefault(key, set()).add((float(coords[0]), float(coords[1])))
    return {key: next(iter(points)) for key, points in matches.items() if len(points) == 1}


def parse_calendar(script):
    """Read the actual route-to-popup mapping and its literal dates."""
    script = re.sub(r'^\s*//.*$', '', script, flags=re.MULTILINE)
    arrays = {}
    for number, body in re.findall(r'var\s+dates(\d+)a\s*=\s*\[([^]]*)\]', script):
        values = re.findall(r"""['"]([^'"]+)['"]""", body)
        remainder = re.sub(r"""['"][^'"]+['"]""", '', body).strip(' ,\t\r\n')
        if not values or remainder or int(number) in arrays:
            raise ValueError(f'North Lincolnshire date array {number} is invalid')
        arrays[int(number)] = [datetime.strptime(value, '%d/%m/%Y').date() for value in values]
    match = re.search(r'function\s+getrouteno\(d\)\s*\{\s*switch\s*\(d\)\s*\{(.*?)default:',
                      script, re.DOTALL)
    if not match:
        raise ValueError('North Lincolnshire popup route mapping not found')
    pairs = re.findall(r'case\s+(\d+)\s*:\s*return\s+dates(\d+)\[0\]', match.group(1))
    mapping = {}
    for route, number in pairs:
        route, number = int(route), int(number)
        if route in mapping or number not in arrays:
            raise ValueError(f'North Lincolnshire route {route} has an invalid date mapping')
        mapping[route] = arrays[number]
    if not mapping:
        raise ValueError('North Lincolnshire popup route mapping is empty')
    return mapping


def parse_closure(html):
    """Extract the dated Christmas closure when the council publishes one."""
    soup = BeautifulSoup(html, 'html.parser')
    heading = soup.find('h1')
    if not heading or 'north lincolnshire mobile library service' not in heading.get_text(' ', strip=True).lower():
        raise ValueError('North Lincolnshire service page is missing its expected heading')
    text = soup.get_text(' ', strip=True)
    if not re.search(r'no\s+Mobile Library visits between', text, re.IGNORECASE):
        return None
    pattern = (r'Christmas and New Year opening times\s+(\d{4})\s*/\s*(\d{4}).*?'
               r'no\s+Mobile Library visits between\s+(\w+)\s+(\d{1,2})\s+(\w+)\s+'
               r'and\s+(\w+)\s+(\d{1,2})\s+(\w+)\s+inclusive')
    match = re.search(pattern, text, re.IGNORECASE)
    if not match:
        raise ValueError('North Lincolnshire closure notice could not be interpreted')
    first_year, second_year, first_day, first_date, first_month, last_day, last_date, last_month = match.groups()
    start = datetime.strptime(f'{first_date} {first_month} {first_year}', '%d %B %Y').date()
    end = datetime.strptime(f'{last_date} {last_month} {second_year}', '%d %B %Y').date()
    if start > end or start.strftime('%A').lower() != first_day.lower() or end.strftime('%A').lower() != last_day.lower():
        raise ValueError('North Lincolnshire closure notice has inconsistent dates')
    return start, end


def make_schedules(features, calendar, closure, today):
    """Represent every active map feature using only published future dates."""
    if not features:
        raise ValueError('North Lincolnshire map contains no active stops')
    counts = {}
    for feature in features:
        p = feature.get('properties') or {}
        key = (normalise_key(p.get('name')), normalise_key(p.get('addr')))
        counts.setdefault(key, set()).add(tuple((feature.get('geometry') or {}).get('coordinates') or ()))
    issues, schedules = [], []
    route_dates = {}
    for feature in features:
        p = feature.get('properties') or {}
        geometry = feature.get('geometry') or {}
        try:
            route = int(p['route_no'])
            community, name, day = p['name'].strip(), p['addr'].strip(), p['day'].strip()
            arrival = datetime.strptime(p['time1'], '%H:%M:%S').strftime('%H:%M')
            departure = datetime.strptime(p['time2'], '%H:%M:%S').strftime('%H:%M')
            coords = geometry['coordinates']
            if not community or not name or geometry.get('type') != 'Point' or len(coords) < 2:
                raise ValueError('missing stop name or map point')
            lon, lat = float(coords[0]), float(coords[1])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f'Invalid North Lincolnshire map feature: {p}') from exc
        if route not in calendar:
            raise ValueError(f'North Lincolnshire route {route} has no popup dates')
        if route not in route_dates:
            dates = calendar[route]
            if len(set(dates)) != len(dates):
                raise ValueError(f'North Lincolnshire route {route} repeats a popup date')
            if dates != sorted(dates):
                issues.append(f'Route {route}: popup dates are not chronological: '
                              + ', '.join(item.isoformat() for item in dates))
            for visit in dates:
                if visit.strftime('%A') != day:
                    issues.append(f'Route {route}: popup date {visit} is not a {day}')
                if closure and closure[0] <= visit <= closure[1]:
                    issues.append(f'Route {route}: popup date {visit} conflicts with the published closure; excluded')
            future = sorted(visit for visit in dates if visit >= today and not (
                closure and closure[0] <= visit <= closure[1]))
            if not future:
                raise ValueError(f'North Lincolnshire route {route} has no current or future popup dates')
            route_dates[route] = (day, future)
        route_day, dates = route_dates[route]
        if route_day != day:
            raise ValueError(f'North Lincolnshire route {route} has conflicting map weekdays')
        key = (normalise_key(community), normalise_key(name))
        stop = name
        if len(counts[key]) > 1:
            stop = f'{name} ({arrival})'
            issues.append(f'Route {route}: {community} - {name} has multiple map points; '
                          f'using arrival time to distinguish {stop}')
        by_day = {}
        for visit in dates:
            by_day.setdefault(visit.strftime('%A'), []).append(visit)
        for actual_day, day_dates in by_day.items():
            interval = 3 if all((visit - day_dates[0]).days % 21 == 0 for visit in day_dates) else 1
            exceptions = [day_dates[0] + timedelta(weeks=interval * i)
                          for i in range((day_dates[-1] - day_dates[0]).days // (interval * 7) + 1)
                          if day_dates[0] + timedelta(weeks=interval * i) not in day_dates]
            schedules.append({
                'Local authority': AUTHORITY, 'Local authority code': AUTHORITY_CODE,
                'Mobile name': 'Mobile Library', 'Route': f'Route {route}', 'Community': community,
                'Stop': stop, 'Address': f'{name}, {community}, North Lincolnshire', 'Day': actual_day,
                'Type': 'Public', 'Arrival': arrival, 'Departure': departure,
                'Frequency': f'FREQ=WEEKLY;INTERVAL={interval}', 'Start': day_dates[0].isoformat(),
                'End': day_dates[-1].isoformat(), 'Exceptions': ','.join(v.isoformat() for v in exceptions),
                'Timetable': BASE_TIMETABLE_URL, '_point': (lon, lat),
            })
    return schedules, issues


def run(archive=None):
    directory = Path(archive) if archive else RAW_DIR / date.today().isoformat()
    files = [('mobile_libraryosm.js', MAP_URL), ('index1.js', CALENDAR_URL),
             ('service.html', BASE_TIMETABLE_URL)]
    contents = {}
    for filename, url in files:
        if archive:
            contents[filename] = (directory / filename).read_bytes()
        else:
            response = requests.get(url, timeout=30)
            response.raise_for_status()
            contents[filename] = response.content
    sources = {name: content.decode('utf-8-sig') for name, content in contents.items()}
    features = parse_features(sources['mobile_libraryosm.js'])
    schedules, issues = make_schedules(features, parse_calendar(sources['index1.js']),
                                       parse_closure(sources['service.html']), date.today())
    directory.mkdir(parents=True, exist_ok=True)
    if not archive:
        for filename, content in contents.items():
            (directory / filename).write_bytes(content)
    report = directory / 'source_issues.csv'
    with report.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['source_issue'])
        writer.writerows([[issue] for issue in issues])
    if issues:
        logging.warning('North Lincolnshire has %d source issues; see %s', len(issues), report)
    geocoder = Geocoder()
    for stop in schedules:
        lon, lat = stop.pop('_point')
        geocoder.remember_stop(AUTHORITY, stop['Community'], stop['Stop'], lon, lat,
                               source='council_gis', source_url=MAP_URL, accuracy='exact')
        location = geocoder.resolve(AUTHORITY, stop['Community'], stop['Stop'], address=stop['Address'])
        stop.update({'GeoX': location.get('geox', ''), 'GeoY': location.get('geoy', ''),
                     'Postcode': location.get('postcode', '')})
    geocoder.save_caches()
    create_mobile_library_file('north_lincolnshire.csv', schedules)
    print(f'Extracted {len(schedules)} North Lincolnshire map features.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, help='Use previously reviewed council sources')
    run(parser.parse_args().archive)
