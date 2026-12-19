"""
Dedicated Staffordshire Mobile Library Extractor.
Fetches the paginated route listing, then each route page (Mobile 1 and 2, Week 1 and 2,
one weekday per page). A route page has a stop timetable and the list of visit dates for the
year ("Dates 2026-27"). Coordinates come from the Geocoder reference cache.
"""

import re
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlparse

from bs4 import BeautifulSoup

from _common import create_mobile_library_file, save_raw
from geocoder import Geocoder
from start_dates import WEEKDAYS, start_issue

RAW_ROOT = Path(__file__).resolve().parent.parent / 'raw' / 'staffordshire'
LOCAL_AUTHORITY = 'Staffordshire'
LOCAL_AUTHORITY_CODE = 'E10000028'
BASE_URL = 'https://www.staffordshire.gov.uk/libraries/mobile-libraries'
FREQUENCY = 'FREQ=WEEKLY;INTERVAL=2'

TIME_RANGE_RE = re.compile(r'(\d{1,2})(?::(\d{2}))?\s*(am|pm)\s*to\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm)', re.IGNORECASE)
ROUTE_LINK_RE = re.compile(r'/libraries/mobile-libraries/(mobile-[a-z0-9-]+)')
TITLE_RE = re.compile(r'(Mobile \d+) - (\w+) \(Week (\d+)\)')
DATES_HEADING_RE = re.compile(r'Dates\s+(\d{4})-\d{2}')


def parse_ampm(h_str, m_str, meridiem):
    """Convert 12-hour clock strings and 'am'/'pm' meridiem to zero-padded 24-hour 'HH:MM'."""
    hours = int(h_str)
    minutes = int(m_str) if m_str else 0
    mer = meridiem.upper()
    if mer == 'PM' and hours != 12:
        hours += 12
    elif mer == 'AM' and hours == 12:
        hours = 0
    return f"{hours:02d}:{minutes:02d}"


def fetch_routes(raw_dir):
    """Archive every page of the route listing and each route page; return {slug: html}."""
    slugs, pending, visited = set(), {0}, set()
    while pending:
        page = min(pending)
        pending.remove(page)
        name = 'mobile-libraries.html' if page == 0 else f'mobile-libraries_page{page}.html'
        html = save_raw(raw_dir, name, f"{BASE_URL}?page={page}")
        page_slugs = set(ROUTE_LINK_RE.findall(html))
        if not page_slugs:
            raise ValueError(f'No Staffordshire routes found on listing page {page}')
        slugs.update(page_slugs)
        visited.add(page)
        for link in BeautifulSoup(html, 'html.parser').select('a[href]'):
            url = urlparse(urljoin(BASE_URL, link['href']))
            if url.netloc != urlparse(BASE_URL).netloc or url.path.rstrip('/') != urlparse(BASE_URL).path:
                continue
            values = parse_qs(url.query).get('page', [])
            if len(values) == 1 and values[0].isdigit():
                linked = int(values[0])
                if linked not in visited:
                    pending.add(linked)
    if visited != set(range(max(visited) + 1)):
        raise ValueError(f'Staffordshire listing has missing page numbers: {sorted(visited)}')
    return {slug: save_raw(Path(raw_dir) / 'routes', f'{slug}.html', f"{BASE_URL}/{slug}")
            for slug in sorted(slugs)}


def parse_visit_dates(soup):
    """Return the sorted visit dates listed under the 'Dates 2026-27' heading.

    The list is grouped by month, April to March, so January-March fall in the following year.
    """
    lines = list(soup.stripped_strings)
    heading = next((i for i, line in enumerate(lines) if DATES_HEADING_RE.match(line)), None)
    if heading is None:
        raise ValueError('No "Dates" heading found')
    first_year = int(DATES_HEADING_RE.match(lines[heading]).group(1))
    dates = []
    for line in lines[heading + 1:]:
        m = re.fullmatch(r'(\d{1,2}) ([A-Z][a-z]+)', line)
        if m:
            visit = datetime.strptime(f"{m.group(1)} {m.group(2)} {first_year}", '%d %B %Y').date()
            dates.append(visit.replace(year=first_year + 1) if visit.month < 4 else visit)
        elif not re.fullmatch(r'[A-Z][a-z]+', line):
            break
    if not dates:
        raise ValueError('No visit dates listed')
    return sorted(dates)


def missed_fortnights(dates):
    """Dates between the first and last visit that fall on the fortnightly rhythm but aren't listed
    (bank holidays and other cancelled visits). A listed date off the rhythm is an error."""
    listed = set(dates)
    visit, missed = dates[0], []
    while visit < dates[-1]:
        if visit not in listed:
            missed.append(visit.isoformat())
        visit += timedelta(weeks=2)
    off_rhythm = [d.isoformat() for d in dates if (d - dates[0]).days % 14]
    if off_rhythm:
        raise ValueError(f"Dates not on a fortnightly rhythm: {off_rhythm}")
    return missed


def parse_route(slug, html):
    """Parse one route page into its mobile, week, day, stop rows and visit dates."""
    soup = BeautifulSoup(html, 'html.parser')
    title = soup.find('h1').get_text(' ', strip=True)
    m_title = TITLE_RE.fullmatch(title)
    day = next((d for d in WEEKDAYS if m_title and m_title.group(2).startswith(d)), None)
    if not day:
        raise ValueError(f"Unrecognised route title {title!r} in {slug}")
    table = soup.find('table')
    if not table:
        raise ValueError(f"No timetable in {slug}")

    stops = []
    for tr in table.find_all('tr')[1:]:
        cols = [c.get_text(' ', strip=True) for c in tr.find_all(['td', 'th'])]
        if any(c.lower() == 'lunch' for c in cols):
            continue
        if len(cols) < 3:
            raise ValueError(f"Unexpected row {cols} in {slug}")
        m_time = TIME_RANGE_RE.search(cols[2])
        if not m_time:
            raise ValueError(f"Unreadable time {cols[2]!r} in {slug}")
        arr = parse_ampm(m_time.group(1), m_time.group(2), m_time.group(3))
        dep = parse_ampm(m_time.group(4), m_time.group(5), m_time.group(6))
        stops.append((cols[0], cols[1], arr, dep))
    if not stops:
        raise ValueError(f"No stops in {slug}")

    return {
        'slug': slug, 'mobile': m_title.group(1), 'week': f'Week {m_title.group(3)}',
        'day': day, 'stops': stops, 'dates': parse_visit_dates(soup),
    }


def build_stops(routes, geocoder):
    """Build stop rows. Start is the first listed visit, End the last; fortnightly dates that
    aren't listed become exceptions."""
    stops = []
    for slug, html in routes.items():
        route = parse_route(slug, html)
        route_name = f"{route['mobile']} - {route['week']} - {route['day']}"
        dates = route['dates']
        start, end = dates[0].isoformat(), dates[-1].isoformat()
        issue = start_issue({'start': start, 'day': route['day'], 'frequency': FREQUENCY})
        if issue:
            raise ValueError(f"{route_name}: {issue}")
        exceptions = ','.join(missed_fortnights(dates))

        for community, location, arr, dep in route['stops']:
            geo = geocoder.resolve(LOCAL_AUTHORITY, community, location)
            stops.append({
                'Local authority': LOCAL_AUTHORITY,
                'Local authority code': LOCAL_AUTHORITY_CODE,
                'Mobile name': route['mobile'],
                'Route': route_name,
                'Community': community,
                'Stop': location,
                'Address': f"{location}, {community}, Staffordshire".strip(', '),
                'Postcode': geo.get('postcode', ''),
                'GeoX': geo.get('geox', ''),
                'GeoY': geo.get('geoy', ''),
                'Day': route['day'],
                'Type': 'Public',
                'Arrival': arr,
                'Departure': dep,
                'Frequency': FREQUENCY,
                'Start': start,
                'End': end,
                'Exceptions': exceptions,
                'Timetable': f"{BASE_URL}/{slug}"
            })
    return stops


def run():
    """Fetch and archive the route pages, geocode stops, and write data/staffordshire.csv."""
    geocoder = Geocoder()
    raw_dir = RAW_ROOT / datetime.now().strftime('%Y-%m-%d')
    routes = fetch_routes(raw_dir)
    print(f"Parsing {len(routes)} route pages for Staffordshire...")
    stops = build_stops(routes, geocoder)
    geocoder.save_caches()
    print(f"Extracted {len(stops)} stops for Staffordshire.")
    create_mobile_library_file('staffordshire.csv', stops)


if __name__ == '__main__':
    run()
