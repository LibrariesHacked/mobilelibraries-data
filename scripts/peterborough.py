"""
Peterborough Libraries Mobile Library Ingestion Script.
Harvests live timetable from https://peterboroughlibraries.org.uk/mobile-service,
parses all 89 stops across 4-weekly routes, geocodes via Geocoder/Nominatim,
and outputs schema-compliant data/peterborough.csv.
"""

import re
from datetime import date, timedelta
from pathlib import Path
from bs4 import BeautifulSoup

from _common import create_mobile_library_file, save_raw
from geocoder import Geocoder
from start_dates import WEEKDAYS, start_issue

AUTHORITY_NAME = 'Peterborough'
AUTHORITY_CODE = 'E06000031'
SLUG = 'peterborough'
TIMETABLE_URL = 'https://peterboroughlibraries.org.uk/mobile-service'
RAW_DIR = Path('raw') / SLUG / date.today().isoformat()
FREQUENCY = 'FREQ=WEEKLY;INTERVAL=4'

# The dates on the page carry no year; the timetable starts in May 2026 and runs on into 2027,
# so the year rolls over whenever a stop's list goes back to an earlier month.
TIMETABLE_YEAR = 2026
# "Week N" route labels count the weeks of the 4-week cycle from this Monday (the week of the
# first listed visits, 26-28 May). The council does not number the weeks.
CYCLE_START = date(2026, 5, 25)
DATE_TOKEN_RE = re.compile(r'(\d{1,2})\s+([A-Za-z]{3})')

MONTH_MAP = {
    'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'may': 5, 'jun': 6,
    'jul': 7, 'aug': 8, 'sep': 9, 'oct': 10, 'nov': 11, 'dec': 12
}

KNOWN_COMMUNITIES = [
    'Ailsworth', 'Bainton', 'Barnack', 'Bretton', 'Castor', 'Cardea',
    'Dogsthorpe', 'Eastfield', 'Etton', 'Eye', 'Fengate', 'Glinton',
    'Gunthorpe', 'Hampton Beach', 'Hampton Hargate', 'Hampton Vale', 'Hampton',
    'Helpston', 'Longthorpe', 'Marholm', 'Maxey', 'Millfield', 'Newborough',
    'New England', 'Northborough', 'Old Fletton', 'Orton Brimbles',
    'Orton Goldhay', 'Orton Longueville', 'Orton Malborne', 'Orton Waterville',
    'Orton Watervillle', 'Orton Wistow', 'Parnwell', 'Paston Ridings', 'Paston',
    'Peakirk', 'Peterborough', 'Stamford', 'Stanground', 'Souththorpe',
    'Sutton', 'Thornhaugh', 'Ufford', 'Walton', 'Werrington', 'Wittering', 'Woodston'
]


def parse_time_range(raw_time):
    """Parse '10.30am - 11am', '12pm - 12.30pm', '9am - 9.30am' into ('HH:MM', 'HH:MM')."""
    parts = [p.strip().lower() for p in re.split(r'\s*[-–]\s*', raw_time)]
    if len(parts) < 2:
        return '', ''

    def to_24h(t_str):
        m = re.match(r'^(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm)?$', t_str)
        if not m:
            return ''
        h = int(m.group(1))
        mins = int(m.group(2) or 0)
        ampm = m.group(3)
        if ampm == 'pm' and h < 12:
            h += 12
        elif ampm == 'am' and h == 12:
            h = 0
        elif not ampm and h < 8:
            h += 12
        return f"{h:02d}:{mins:02d}"

    return to_24h(parts[0]), to_24h(parts[1])


def parse_dates(dates_str):
    """Parse '27 May. 24 Jun. 22 Jul.' into dates, moving into the next year when the month goes back."""
    cleaned = re.sub(r'\s+', ' ', dates_str).strip().rstrip('.')
    tokens = [t.strip() for t in cleaned.split('.') if t.strip()]
    dates, year, last_month = [], TIMETABLE_YEAR, 0
    for token in tokens:
        m = DATE_TOKEN_RE.fullmatch(token)
        if not m or m.group(2).lower() not in MONTH_MAP:
            raise ValueError(f"Unreadable visit date {token!r} in {dates_str!r}")
        month = MONTH_MAP[m.group(2).lower()]
        if month < last_month:
            year += 1
        last_month = month
        dates.append(date(year, month, int(m.group(1))))
    if not dates:
        raise ValueError(f"No visit dates in {dates_str!r}")
    return dates


def visit_schedule(dates):
    """Day, cycle week, start, end and exceptions for a stop's listed 4-weekly visit dates.

    Dates missing from the 4-weekly rhythm between the first and last listed visit are exceptions.
    """
    first, last = dates[0], dates[-1]
    weekdays = {d.weekday() for d in dates}
    off_rhythm = [d.isoformat() for d in dates if (d - first).days % 28]
    if len(weekdays) != 1 or off_rhythm or dates != sorted(dates) or first.weekday() > 4:
        raise ValueError(f"Visit dates are not on one weekday and a 4-weekly rhythm: {[d.isoformat() for d in dates]}")
    weeks = {((d - timedelta(days=d.weekday()) - CYCLE_START).days // 7) % 4 + 1 for d in dates}
    listed = set(dates)
    exceptions = []
    visit = first
    while visit < last:
        if visit not in listed:
            exceptions.append(visit.isoformat())
        visit += timedelta(days=28)
    return {
        'day': WEEKDAYS[first.weekday()],
        'cycle_week': weeks.pop(),
        'start': first.isoformat(),
        'end': last.isoformat(),
        'exceptions': ','.join(exceptions),
    }


def split_location(loc_str):
    """Split location string into (community, stop)."""
    s = re.sub(r'\s+', ' ', loc_str).strip().rstrip('.')
    if ' - ' in s:
        comm, stop = [p.strip() for p in s.split(' - ', 1)]
        comm = comm.replace('Orton Watervillle', 'Orton Waterville')
        return comm, stop

    for comm in KNOWN_COMMUNITIES:
        if s.lower().startswith(comm.lower()):
            rest = s[len(comm):].strip(' -,')
            clean_comm = comm.replace('Orton Watervillle', 'Orton Waterville')
            if not rest:
                return clean_comm, clean_comm
            return clean_comm, rest

    return 'Peterborough', s


def parse_stops(html):
    """Parse the timetable table into one record per stop."""
    table = BeautifulSoup(html, 'html.parser').find('table')
    stops_raw = []
    for tr in table.find_all('tr')[1:]:
        cols = [c.get_text(' ', strip=True) for c in tr.find_all(['th', 'td'])]
        if len(cols) < 3:
            continue
        loc_raw, time_raw, dates_raw = cols[0], cols[1], cols[2]
        arr, dep = parse_time_range(time_raw)
        if not arr or not dep:
            raise ValueError(f"Unreadable time {time_raw!r} for {loc_raw!r}")

        comm, stop = split_location(loc_raw)
        schedule = visit_schedule(parse_dates(dates_raw))
        stops_raw.append({'community': comm, 'stop': stop, 'arrival': arr, 'departure': dep, **schedule})
    return stops_raw


def build_rows(stops_raw, geocoder):
    """Build output rows. A route is one day of the 4-week cycle: all stops visited on that
    weekday in the same week of the cycle."""
    processed = []
    for item in stops_raw:
        route_name = f"Week {item['cycle_week']} - {item['day']}"
        comm = item['community']
        stop = item['stop']
        addr = f"{stop}, {comm}, Peterborough" if comm.lower() not in stop.lower() else f"{stop}, Peterborough"

        geo = geocoder.resolve(AUTHORITY_NAME, comm, stop, address=addr)
        geox = geo.get('geox', '')
        geoy = geo.get('geoy', '')
        pc = geo.get('postcode', '')
        if not geox or not geoy:
            # Fallback to Peterborough city centre if community lookup missed
            geo2 = geocoder.resolve(AUTHORITY_NAME, 'Peterborough', stop, address=addr)
            geox = geo2.get('geox', '')
            geoy = geo2.get('geoy', '')
            pc = geo2.get('postcode', '')

        stop_type = 'Private' if any(w in stop.lower() for w in ['school', 'nursery', 'care home', 'college', 'academy']) else 'Public'

        processed.append({
            'Local authority': AUTHORITY_NAME,
            'Local authority code': AUTHORITY_CODE,
            'Mobile name': 'Peterborough Mobile Library',
            'Route': route_name,
            'Community': comm,
            'Stop': stop,
            'Address': addr,
            'Postcode': pc,
            'GeoX': f"{float(geox):.5f}" if geox else '',
            'GeoY': f"{float(geoy):.5f}" if geoy else '',
            'Day': item['day'],
            'Type': stop_type,
            'Arrival': item['arrival'],
            'Departure': item['departure'],
            'Frequency': FREQUENCY,
            'Start': item['start'],
            'End': item['end'],
            'Exceptions': item['exceptions'],
            'Timetable': TIMETABLE_URL,
        })

    processed.sort(key=lambda x: (x['Route'], x['Arrival']))
    for row in processed:
        issue = start_issue({'start': row['Start'], 'day': row['Day'], 'frequency': row['Frequency']})
        if issue:
            raise ValueError(f"{row['Stop']}: {issue}")
    return processed


def run():
    html = save_raw(RAW_DIR, 'mobile_service.html', TIMETABLE_URL)
    geocoder = Geocoder()
    processed = build_rows(parse_stops(html), geocoder)
    geocoder.save_caches()
    create_mobile_library_file('peterborough.csv', processed)
    print(f"Saved {len(processed)} stops to data/peterborough.csv across {len({r['Route'] for r in processed})} routes.")


if __name__ == '__main__':
    run()
