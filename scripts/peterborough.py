"""
Peterborough Libraries Mobile Library Ingestion Script.
Harvests live timetable from https://peterboroughlibraries.org.uk/mobile-service,
parses all 89 stops across 4-weekly routes, geocodes via Geocoder/Nominatim,
and outputs schema-compliant data/peterborough.csv.
"""

import re
import time
import urllib.request
from datetime import datetime
from pathlib import Path
from bs4 import BeautifulSoup

from _common import create_mobile_library_file
from geocoder import Geocoder

AUTHORITY_NAME = 'Peterborough'
AUTHORITY_CODE = 'E06000031'
SLUG = 'peterborough'
TIMETABLE_URL = 'https://peterboroughlibraries.org.uk/mobile-service'
RAW_DIR = Path('raw') / SLUG / '2026-12-09'
HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) LibrariesHacked/1.0'}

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


def parse_first_date(dates_str):
    """Extract first date in 2026 (or 2027) and return (iso_date, weekday_name)."""
    matches = re.findall(r'(\d{1,2})\s+([A-Za-z]{3})', dates_str)
    for d_str, m_str in matches:
        m_num = MONTH_MAP.get(m_str.lower())
        if not m_num:
            continue
        d_num = int(d_str)
        # Dates on the page are 2026 (except Jan-Apr on New England are 2027)
        year = 2027 if (m_num <= 4 and '16 Dec' in dates_str) else 2026
        try:
            dt = datetime(year, m_num, d_num)
            return dt.strftime('%Y-%m-%d'), dt.strftime('%A')
        except ValueError:
            continue
    return '2026-06-01', 'Tuesday'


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


def run():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    raw_file = RAW_DIR / 'mobile_service.html'
    if not raw_file.exists():
        req = urllib.request.Request(TIMETABLE_URL, headers=HEADERS)
        html = urllib.request.urlopen(req, timeout=20).read().decode('utf-8', errors='ignore')
        raw_file.write_text(html, encoding='utf-8')
    else:
        html = raw_file.read_text(encoding='utf-8')

    soup = BeautifulSoup(html, 'html.parser')
    table = soup.find('table')
    rows = table.find_all('tr')[1:]

    geocoder = Geocoder()
    stops_raw = []
    route_groups = {}

    for tr in rows:
        cols = [c.get_text(' ', strip=True) for c in tr.find_all(['th', 'td'])]
        if len(cols) < 3:
            continue
        loc_raw, time_raw, dates_raw = cols[0], cols[1], cols[2]
        arr, dep = parse_time_range(time_raw)
        if not arr or not dep:
            continue

        comm, stop = split_location(loc_raw)
        start_iso, day_name = parse_first_date(dates_raw)
        # Group stops that share the same date schedule into a route
        norm_dates = re.sub(r'\s+', ' ', dates_raw.strip())
        if norm_dates not in route_groups:
            route_groups[norm_dates] = (day_name, len(route_groups) + 1)

        stops_raw.append({
            'community': comm,
            'stop': stop,
            'arrival': arr,
            'departure': dep,
            'start': start_iso,
            'day': day_name,
            'norm_dates': norm_dates,
        })

    # Name routes cleanly by cycle day (e.g. "Week 1 - Tuesday")
    day_counters = {}
    date_to_route_name = {}
    for norm_dates, (day_name, _) in sorted(route_groups.items(), key=lambda x: x[1][1]):
        day_counters[day_name] = day_counters.get(day_name, 0) + 1
        date_to_route_name[norm_dates] = f"Week {day_counters[day_name]} - {day_name}"

    processed = []
    for item in stops_raw:
        comm = item['community']
        stop = item['stop']
        route_name = date_to_route_name[item['norm_dates']]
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
            'Frequency': 'FREQ=WEEKLY;INTERVAL=4',
            'Start': item['start'],
            'End': '2027-06-30',
            'Exceptions': '',
            'Timetable': TIMETABLE_URL,
        })

    processed.sort(key=lambda x: (x['Route'], x['Arrival']))
    geocoder.save_caches()
    create_mobile_library_file('peterborough.csv', processed)
    print(f"Saved {len(processed)} stops to data/peterborough.csv across {len(route_groups)} routes.")


if __name__ == '__main__':
    run()
