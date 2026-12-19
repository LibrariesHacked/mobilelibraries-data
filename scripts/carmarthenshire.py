"""Carmarthenshire: mobile library, one web page per stop.

Source: an index page listing ~60 stops; each stop page shows its next visit
(date, weekday, times), location and route. Stops with no upcoming visit are
archived to history/ rather than published as active.
Output: data/carmarthenshire.csv
"""

import csv
import logging
import re
from datetime import datetime, timedelta

import bs4

import _common as c

AUTHORITY, CODE, SLUG = 'Carmarthenshire', 'W06000010', 'carmarthenshire'
DOMAIN = 'https://www.carmarthenshire.gov.wales'
INDEX_PATH = '/council-services/libraries-archives/mobile-libraries/'
VEHICLE = 'Carmarthenshire Mobile Library'

BBOX = (51.65, 52.15, -4.65, -3.70)
RENAMES = {'Crosshands': 'Cross Hands', 'Banc y felin': 'Bancyfelin', 'Mynyddygarreg': 'Mynydd-y-garreg'}
# "Llansteffan Square", "Llanybri Hen Gapel", "Llanpumsaint 1" -> the village name only.
SUFFIX = re.compile(r'\s+(Square|Y Wesle|Ger-Y-Capel|Hall|Ger Y Marbell|Hen Gapel|1)$', re.I)
VISIT = re.compile(r'(\d{2}/\d{2}/\d{4})\s*~\s*(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)'
                   r'\s+(\d{1,2}[:.]\d{2})\s*[-\u2013]\s*(\d{1,2}[:.]\d{2})', re.I)


def parse_stop_page(html, url):
    """Parse one stop page into a dict, or None if it isn't a stop page.

    `active` is False when no upcoming visit is listed. For active stops the
    Active schedules use the listed visit dates and end at the last one.
    """
    content = bs4.BeautifulSoup(html, 'html.parser')
    page = content.find(id='content') or content
    heading = page.find('h1')
    dates = page.find('div', class_='mobileLibraryDates')
    if not heading or not dates:
        return None

    # The <h1> reads "<Community>  <n>: Village - Village - Village" (n = route number).
    sub = heading.find('span', class_='small')
    route = f"Route {' '.join(sub.get_text(' ', strip=True).split())}" if sub else 'Route 1'
    if sub:
        sub.extract()
    community = ' '.join(heading.get_text(' ', strip=True).split())

    text = '\n'.join(' '.join(p.get_text(' ', strip=True).split()) for p in dates.find_all(['p', 'li']))
    stop = community
    for p in dates.find_all('p'):
        line = ' '.join(p.get_text(' ', strip=True).split())
        if 'Location:' in line:
            location = re.sub(r'\s*View location.*$', '', line.split('Location:', 1)[1], flags=re.I).strip()
            stop = location.split(' - ', 1)[-1].strip() or stop

    visit = VISIT.search(text)
    base = {'route': route, 'community': community, 'stop': stop, 'url': url}
    if not visit:
        return {**base, 'active': False}

    visits = VISIT.findall(text)
    listed = re.findall(r'(\d{2}/\d{2}/\d{4})\s*~', text)
    if len(visits) != len(listed):
        raise ValueError(f'Carmarthenshire stop has inconsistent visit dates: {url}')
    grouped = {}
    for raw_date, raw_day, raw_arrival, raw_departure in visits:
        day = raw_day.title()
        day_date = datetime.strptime(raw_date, '%d/%m/%Y')
        if day_date.strftime('%A') != day:
            raise ValueError(f'Carmarthenshire stop has conflicting weekday: {url}, {raw_date}')
        key = (day, c.to_24h(raw_arrival), c.to_24h(raw_departure))
        grouped.setdefault(key, []).append(day_date)
    schedules, issues = [], []
    for (day, arrival, departure), dates in grouped.items():
        if len(set(dates)) != len(dates):
            issues.append(f'{url}: source repeats a visit for {day} at {arrival}')
        dates = sorted(set(dates))
        interval = 3 if all((d - dates[0]).days % 21 == 0 for d in dates) else 1
        exceptions = [dates[0] + timedelta(weeks=interval * i)
                      for i in range((dates[-1] - dates[0]).days // (7 * interval) + 1)
                      if dates[0] + timedelta(weeks=interval * i) not in dates]
        schedules.append({'day': day, 'arrival': arrival, 'departure': departure, 'interval': interval,
                          'start': dates[0].strftime('%Y-%m-%d'), 'end': dates[-1].strftime('%Y-%m-%d'),
                          'exceptions': ','.join(d.strftime('%Y-%m-%d') for d in exceptions)})
    return {**base, 'active': True, 'schedules': schedules, 'issues': issues}


def locate(community, stop, cache, session, pc_cache):
    """Return (lat, lng, postcode) for a stop, updating the shared cache."""
    village = SUFFIX.sub('', community).strip()
    lat, lng = c.geocode_place(AUTHORITY, community, stop, cache, session,
                               BBOX, RENAMES,
                               lookup_community=village)
    return lat, lng, c.reverse_geocode_postcode(lat, lng, pc_cache)


def main():
    today = datetime.now().strftime('%Y-%m-%d')
    raw_dir = c.ROOT / 'raw' / SLUG / today
    index = bs4.BeautifulSoup(c.save_raw(raw_dir, 'index.html', DOMAIN + INDEX_PATH), 'html.parser')
    paths = sorted({a['href'] for a in index.find_all('a', href=True)
                    if a['href'].startswith(INDEX_PATH) and a['href'].rstrip('/') != INDEX_PATH.rstrip('/')})
    print(f'Found {len(paths)} stop pages')
    if not paths:
        raise ValueError('Carmarthenshire index contains no stop pages; existing data was not changed')

    cache, session, pc_cache = c.load_geocache(), {}, {}
    rows, unscheduled, issues = [], [], []
    for path in paths:
        url = DOMAIN + path
        html = c.save_raw(raw_dir / 'stops', path.rstrip('/').split('/')[-1] + '.html', url)
        stop = parse_stop_page(html, url)
        if not stop:
            raise ValueError(f'Carmarthenshire stop page could not be parsed: {url}')
        lat, lng, postcode = locate(stop['community'], stop['stop'], cache, session, pc_cache)
        common = {'Local authority': AUTHORITY, 'Local authority code': CODE, 'Mobile name': VEHICLE,
                  'Route': stop['route'], 'Community': stop['community'], 'Stop': stop['stop'],
                  'Address': c.format_address(stop['stop'], stop['community'], 'Carmarthenshire'),
                  'Postcode': postcode, 'GeoX': lng, 'GeoY': lat, 'Type': 'Public'}
        if stop['active']:
            issues.extend(stop['issues'])
            for schedule in stop['schedules']:
                rows.append({**common, 'Day': schedule['day'], 'Arrival': schedule['arrival'],
                             'Departure': schedule['departure'],
                             'Frequency': f"FREQ=WEEKLY;INTERVAL={schedule['interval']}",
                             'Start': schedule['start'], 'End': schedule['end'],
                             'Exceptions': schedule['exceptions'], 'Timetable': stop['url']})
        else:
            issues.append(f'{url}: stop has no listed visit dates')
            unscheduled.append({**common, 'Day': '', 'Arrival': '', 'Departure': '',
                                'Frequency': 'FREQ=WEEKLY;INTERVAL=3', 'Start': '',
                                'Dataset slug': SLUG, 'Archive source': stop['url'],
                                'Status': 'Suspended / Unscheduled'})

    print(f'{len(rows)} active, {len(unscheduled)} unscheduled stops')
    if not rows:
        raise ValueError('Carmarthenshire has no dated active stops; existing data was not changed')
    with (raw_dir / 'source_issues.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(['source_issue'])
        writer.writerows([[issue] for issue in issues])
    if issues:
        logging.warning('Carmarthenshire has %d source issues; see %s', len(issues), raw_dir / 'source_issues.csv')
    c.save_geocache(cache, session)
    c.archive_stops(unscheduled)
    c.create_mobile_library_file(f'{SLUG}.csv', rows)
    c.validate_dataset(c.DATA_OUTPUT / f'{SLUG}.csv')
    c.register_vehicles(AUTHORITY, SLUG, {VEHICLE: '3-weekly rural mobile library with Wi-Fi hotspot'})
    c.update_service(CODE, has_mobile_service='Yes', status='Active Verified',
                     source_url=DOMAIN + INDEX_PATH, source_format='HTML Stop Pages',
                     notes=f'Harvested {len(rows)} active schedule records ({len(unscheduled)} unscheduled '
                           'archived to history) across 3-weekly routes.')


if __name__ == '__main__':
    main()
