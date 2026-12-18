"""Pembrokeshire: 4-weekly village mobile library, routes A-H.

Source: a single HTML page on pembrokeshire.gov.uk with free-text route timetables.
Output: data/pembrokeshire.csv
"""

import re
from datetime import date, datetime, timedelta

import bs4

import _common as c

AUTHORITY, CODE, SLUG = 'Pembrokeshire', 'W06000009', 'pembrokeshire'
URL = ('https://www.pembrokeshire.gov.uk/pembrokeshire-libraries/'
       'mobile-library-service-and-library-at-home')
VEHICLE = 'Pembrokeshire Mobile Library'

BBOX = (51.60, 52.12, -5.35, -4.50)
DEFAULT_CENTRE = (51.8017, -4.9708)
RENAMES = {'Glanrhyd (Penrallt)': 'Moylegrove', 'St. Dogmaels': 'St Dogmaels',
           'St.Florence': 'St Florence', 'St.Ishmaels': 'St Ishmaels',
           'Hayscastle Cross': 'Hayscastle', 'Simpson Cross': 'Roch',
           'Bwlch y Groes': 'Clydey', 'Blaenffos': 'Boncath'}

ROUTE_HEADER = re.compile(r'^([A-H]):\s*(.+)$')                    # "A: Brynberian - Glandwr"
DAY_HEADER = re.compile(r'^(Monday|Tuesday|Wednesday|Thursday|Friday)\s+\d+', re.I)  # "Thursday 15 October, 12 November"
DATE_TOKEN = re.compile(r'(?:(Monday|Tuesday|Wednesday|Thursday|Friday)\s+)?(\d{1,2})\s+([A-Za-z]+)', re.I)
YEAR_LINE = re.compile(r'^Timetable\s+\w+\s+to\s+\w+\s+(\d{4})$', re.I)  # "Timetable October to December 2026"
FREQUENCY = 'FREQ=WEEKLY;INTERVAL=4'
STOP_LINE = re.compile(r'^(.+?)\s+(\d{1,2}[:.]\d{2}\s*(?:am|pm)?)\s*[-\u2013]\s*'
                       r'(\d{1,2}[:.]\d{2}\s*(?:am|pm)?)$', re.I)  # "Spittal, The Green  9:15am - 9:45am"


def parse_dates(line, year):
    """Visit dates in a header such as "Friday 2 October, 30 October, MONDAY 21 December".

    Returns (header weekday, [(date, weekday named in the source or '')]).
    """
    dates = []
    for m in DATE_TOKEN.finditer(line):
        month = datetime.strptime(m.group(3)[:3], '%b').month
        dates.append((date(year, month, int(m.group(2))), (m.group(1) or '').title()))
    if not dates:
        raise ValueError(f'No visit dates in {line!r}')
    return DAY_HEADER.match(line).group(1).title(), dates


def visit_cycle(day, dates):
    """First visit and last listed date of a route, from its 4-weekly dates.

    A date given with its own weekday (a visit moved to another day, e.g. over Christmas)
    replaces the regular slot; it is not a regular date so can't start the cycle.
    """
    regular = [d for d, named in dates if not named or named == day]
    if not regular:
        raise ValueError(f'{day} route has no regular visit dates')
    if any(named and d.strftime('%A') != named for d, named in dates):
        raise ValueError(f'Named weekday does not match visit date: {dates}')
    if any(d.strftime('%A') != day for d in regular):
        raise ValueError(f'{day} route has dates on another weekday: {regular}')
    if any((d - regular[0]).days % 28 for d in regular):
        raise ValueError(f'Dates are not on a 4-weekly cycle: {regular}')
    return min(regular), regular, max(d for d, _ in dates)


def parse_page(html):
    """Walk the page text line by line, tracking the current route, weekday and visit dates.

    Returns (route, day, community, stop, arrival, departure, start, regular_dates, last_date) tuples.
    """
    lines = [c.sanitize_text(l)
             for l in bs4.BeautifulSoup(html, 'html.parser').get_text('\n').splitlines()]
    year = next((int(m.group(1)) for l in lines if (m := YEAR_LINE.match(l))), None)
    if year is None:
        raise ValueError('Timetable year not found on page')
    route = day = ''
    start = regular = last = None
    moved = []
    stops = []
    for line in filter(None, lines):
        if m := ROUTE_HEADER.match(line):
            route, day = f'Route {m.group(1)}: {m.group(2).strip()}', ''
        elif route and DAY_HEADER.match(line):
            day, dates = parse_dates(line, year)
            start, regular, last = visit_cycle(day, dates)
            moved = [(d, named) for d, named in dates if named and named != day]
        elif route and day and (m := STOP_LINE.match(line)):
            place = m.group(1).strip()
            community, stop = [p.strip() for p in place.split(',', 1)] if ',' in place else (place, place)
            stops.append((route, day, community, stop, c.to_24h(m.group(2)), c.to_24h(m.group(3)), start, regular, last))
            for moved_date, moved_day in moved:
                stops.append((f'{route} (moved {moved_date.isoformat()})', moved_day, community, stop,
                              c.to_24h(m.group(2)), c.to_24h(m.group(3)),
                              moved_date, [moved_date], moved_date))
    return stops


def main():
    raw_dir = c.ROOT / 'raw' / SLUG / datetime.now().strftime('%Y-%m-%d')
    html = c.save_raw(raw_dir, 'mobile_library.html', URL)
    cache, session, pc_cache, rows = c.load_geocache(), {}, {}, []

    parsed = parse_page(html)
    for route, day, community, stop, arrival, departure, start, regular, end in parsed:
        # a 4-weekly slot before the end that the page doesn't list is not visited
        slots = [start + timedelta(weeks=4 * k) for k in range((end - start).days // 28 + 1)]
        exceptions = ','.join(d.isoformat() for d in slots if d not in regular)
        lat, lng = c.geocode_place(AUTHORITY, community, stop, cache, session,
                                   BBOX, AUTHORITY, DEFAULT_CENTRE, RENAMES)
        cache[f'{AUTHORITY}:{community}:{stop}'.lower()] = (lat, lng)
        rows.append({
            'Local authority': AUTHORITY, 'Local authority code': CODE,
            'Mobile name': VEHICLE, 'Route': route, 'Community': community, 'Stop': stop,
            'Address': c.format_address(stop, community, 'Pembrokeshire'),
            'Postcode': c.reverse_geocode_postcode(lat, lng, pc_cache),
            'GeoX': lng, 'GeoY': lat, 'Day': day, 'Type': 'Public',
            'Arrival': arrival, 'Departure': departure,
            'Frequency': FREQUENCY, 'Start': start.isoformat(), 'End': end.isoformat(),
            'Exceptions': exceptions, 'Timetable': URL,
        })

    c.save_geocache(cache)
    c.create_mobile_library_file(f'{SLUG}.csv', rows)
    c.validate_dataset(c.DATA_OUTPUT / f'{SLUG}.csv')
    c.register_vehicles(AUTHORITY, SLUG, {VEHICLE: '4-weekly village routes A-H'})
    c.update_service(CODE, has_mobile_service='Yes', status='Active Verified',
                     source_url=URL, source_format='HTML Timetable',
                     notes=f'Harvested {len(rows)} stops across 8 village routes (A-H) on a 4-week cycle.')


if __name__ == '__main__':
    main()
