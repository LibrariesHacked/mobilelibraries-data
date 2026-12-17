"""Neath Port Talbot: 3-weekly mobile library, Weeks 1-3.

Source: one HTML page per week on npt.gov.uk (a table per weekday, headed by the dates
that weekday is visited, e.g. "November 3rd, November 24th, December 15th").
Output: data/neath_port_talbot.csv
"""

import re
from datetime import date, datetime

import bs4

import _common as c
from start_dates import start_issue

AUTHORITY, CODE, SLUG = 'Neath Port Talbot', 'W06000012', 'neath_port_talbot'
INDEX_URL = 'https://www.npt.gov.uk/libraries/library-delivery-service/mobile-library-service/'
WEEK_URL = INDEX_URL + 'week-{n}-route/'
VEHICLE = 'Neath Port Talbot Mobile Library'
WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
FREQUENCY = 'FREQ=WEEKLY;INTERVAL=3'
MONTHS = ['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august',
          'september', 'october', 'november', 'december']
DATE_RE = re.compile(r'(' + '|'.join(MONTHS) + r')\s+(\d{1,2})(?:st|nd|rd|th)?', re.IGNORECASE)

BBOX = (51.50, 51.85, -3.95, -3.55)
DEFAULT_CENTRE = (51.6631, -3.8035)
RENAMES = {"Godre'r graig": 'Godrergraig', 'Gwaun Cae Gurwen': 'Gwaun-Cae-Gurwen'}


def parse_dates(text, day):
    """Visit dates from a heading like 'November 3rd, November 24th'. The page gives no year,
    so use the nearest year in which every date falls on `day`."""
    pairs = [(MONTHS.index(m.lower()) + 1, int(d)) for m, d in DATE_RE.findall(text)]
    if not pairs:
        raise ValueError(f"No visit dates found for {day}: {text!r}")
    this_year = datetime.now().year
    for year in (this_year, this_year - 1, this_year + 1):
        try:
            dates = [date(year, m, d) for m, d in pairs]
        except ValueError:
            continue
        if all(d.strftime('%A') == day for d in dates):
            return dates
    raise ValueError(f"Dates {text!r} are not all {day}s in {this_year - 1}-{this_year + 1}")


def parse_week(html):
    """Return (day, location, venue, arrival, departure, visit_dates) for every stop on a week page.

    Each weekday is an <h2>, then an <h3> of visit dates, then a Location/Venue/Time table.
    """
    stops = []
    for heading in bs4.BeautifulSoup(html, 'html.parser').find_all('h2'):
        day = heading.get_text(' ', strip=True)
        container = heading.find_parent('div', class_='container')
        table = container.find('table') if day in WEEKDAYS and container else None
        if day in WEEKDAYS and table is None:
            raise ValueError(f"No stop table found under {day}")
        dates = parse_dates(table.find_previous('h3').get_text(' ', strip=True), day) if table else []
        for row in (table.find_all('tr') if table else []):
            cells = [td.get_text(' ', strip=True) for td in row.find_all(['td', 'th'])]
            if len(cells) < 3 or cells[0].lower() == 'location':
                continue
            times = re.findall(r'\d{1,2}[:.]\d{2}', cells[2])
            if len(times) == 2:
                arrival, departure = c.to_24h(times[0]), c.to_24h(times[1])
            elif cells[2].strip().upper() == 'PM':
                arrival, departure = '13:30', '15:00'  # "PM" = unspecified afternoon slot
            else:
                raise ValueError(f"Unreadable time {cells[2]!r} for {cells[0]} / {cells[1]}")
            stops.append((day, cells[0], cells[1], arrival, departure, dates))
    return stops


def stop_type(venue):
    """School-only visits aren't open to the public (the Briton Ferry layby is)."""
    venue = venue.lower()
    if 'former ynysmaerdy primary school' in venue:
        return 'Public'
    return 'Private' if 'school visit only' in venue or 'primary school' in venue else 'Public'


def build_rows(weeks, geocode):
    """Rows for every stop. `weeks` maps week number to (url, parse_week output); `geocode` maps
    (community, venue) to (lat, lng, postcode).

    Start is the earliest date the page lists for that weekday; End is the last date listed
    anywhere (the page publishes dates up to the Christmas break only).
    """
    end = max(d for _, stops in weeks.values() for stop in stops for d in stop[5])
    rows = []
    for week, (url, stops) in weeks.items():
        for day, community, venue, arrival, departure, dates in stops:
            gaps = {(b - a).days for a, b in zip(dates, dates[1:])}
            if gaps - {21}:
                raise ValueError(f"Week {week} {day} dates are not every 3 weeks: {dates}")
            lat, lng, postcode = geocode(community, venue)
            row = {
                'Local authority': AUTHORITY, 'Local authority code': CODE,
                'Mobile name': VEHICLE, 'Route': f'Week {week} {day}',
                'Community': community, 'Stop': venue,
                'Address': c.format_address(venue, community, 'Neath Port Talbot'),
                'Postcode': postcode,
                'GeoX': lng, 'GeoY': lat, 'Day': day, 'Type': stop_type(venue),
                'Arrival': arrival, 'Departure': departure,
                'Frequency': FREQUENCY,
                'Start': min(dates).isoformat(), 'End': end.isoformat(),
                'Exceptions': '', 'Timetable': url,
            }
            issue = start_issue({'start': row['Start'], 'day': day, 'frequency': FREQUENCY})
            if issue:
                raise ValueError(f"{row['Route']}: {issue}")
            rows.append(row)
    return rows


def main():
    raw_dir = c.ROOT / 'raw' / SLUG / datetime.now().strftime('%Y-%m-%d')
    c.save_raw(raw_dir, 'mobile_library_service.html', INDEX_URL)
    cache, session, pc_cache = c.load_geocache(), {}, {}

    weeks = {}
    for week in (1, 2, 3):
        url = WEEK_URL.format(n=week)
        weeks[week] = (url, parse_week(c.save_raw(raw_dir, f'week_{week}.html', url)))

    def geocode(community, venue):
        lat, lng = c.geocode_place(AUTHORITY, community, venue, cache, session,
                                   BBOX, AUTHORITY, DEFAULT_CENTRE, RENAMES)
        cache[f'{AUTHORITY}:{community}:{venue}'.lower()] = (lat, lng)
        return lat, lng, c.reverse_geocode_postcode(lat, lng, pc_cache)

    rows = build_rows(weeks, geocode)

    c.save_geocache(cache)
    c.create_mobile_library_file(f'{SLUG}.csv', rows)
    c.validate_dataset(c.DATA_OUTPUT / f'{SLUG}.csv')
    c.register_vehicles(AUTHORITY, SLUG, {VEHICLE: '3-weekly mobile library service'})
    c.update_service(CODE, has_mobile_service='Yes', status='Active Verified',
                     source_url=INDEX_URL, source_format='HTML Table',
                     notes=f'Harvested {len(rows)} stops across Week 1-3 routes on a 3-week cycle.')


if __name__ == '__main__':
    main()
