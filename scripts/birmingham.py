"""
Birmingham City Council Mobile Library Ingestion Script.
Harvests live timetable from https://www.birmingham.gov.uk/info/50163/library_services/1479/mobile_library_service/3,
parses all 6 day tables (Monday-Saturday), geocodes stops via Geocoder/Nominatim,
and outputs schema-compliant data/birmingham.csv.
"""

import re
import urllib.request
from pathlib import Path
from bs4 import BeautifulSoup

from _common import create_mobile_library_file
from geocoder import Geocoder

AUTHORITY_NAME = 'Birmingham'
AUTHORITY_CODE = 'E08000025'
SLUG = 'birmingham'
TIMETABLE_URL = 'https://www.birmingham.gov.uk/info/50163/library_services/1479/mobile_library_service/3'
RAW_DIR = Path('raw') / SLUG / '2026-12-09'
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
}

# Monday and Saturday list their dates on the page (7 & 21 Dec, 4 & 18 Jan; 16 Jan, 13 Feb,
# 13 Mar): start/end are the first/last listed. Tuesday-Friday run every week with no dates given.
DAY_SCHEDULE = {
    'Monday': ('FREQ=WEEKLY;INTERVAL=2', '2026-12-07', '2027-01-18'),
    'Tuesday': ('FREQ=WEEKLY;INTERVAL=1', '2026-12-08', ''),
    'Wednesday': ('FREQ=WEEKLY;INTERVAL=1', '2026-12-09', ''),
    'Thursday': ('FREQ=WEEKLY;INTERVAL=1', '2026-12-10', ''),
    'Friday': ('FREQ=WEEKLY;INTERVAL=1', '2026-12-11', ''),
    'Saturday': ('FREQ=WEEKLY;INTERVAL=4', '2027-01-16', '2027-03-13'),
}


def parse_time_str(t_str):
    """Convert '10:00am', 'midday', '2:15pm', '12:15pm' to 'HH:MM'."""
    s = t_str.strip().lower()
    if s == 'midday' or s == 'noon':
        return '12:00'
    m = re.match(r'^(\d{1,2}):(\d{2})\s*(am|pm)?$', s)
    if not m:
        return ''
    h = int(m.group(1))
    mins = int(m.group(2))
    ampm = m.group(3)
    if ampm == 'pm' and h < 12:
        h += 12
    elif ampm == 'am' and h == 12:
        h = 0
    return f"{h:02d}:{mins:02d}"


def parse_time_range(raw):
    """Parse '10:00am to 11:00am', '11:20am to midday', 'Midday to 4:00pm'."""
    parts = [p.strip() for p in re.split(r'\s+to\s+', raw, flags=re.IGNORECASE)]
    if len(parts) < 2:
        return '', ''
    return parse_time_str(parts[0]), parse_time_str(parts[1])


def run():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    raw_file = RAW_DIR / 'mobile_timetable.html'
    if not raw_file.exists():
        req = urllib.request.Request(TIMETABLE_URL, headers=HEADERS)
        html = urllib.request.urlopen(req, timeout=20).read().decode('utf-8', errors='ignore')
        raw_file.write_text(html, encoding='utf-8')
    else:
        html = raw_file.read_text(encoding='utf-8')

    soup = BeautifulSoup(html, 'html.parser')
    main = soup.find('main') or soup.body
    tables = main.find_all('table')

    geocoder = Geocoder()
    processed = []
    days_order = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']

    for idx, tbl in enumerate(tables):
        if idx >= len(days_order):
            break
        day = days_order[idx]
        freq, start_dt, end_dt = DAY_SCHEDULE[day]
        rows = tbl.find_all('tr')
        if not rows:
            continue
        headers = [th.get_text(' ', strip=True).lower() for th in rows[0].find_all(['th', 'td'])]
        has_vehicle_col = any('vehicle' in h for h in headers)

        for tr in rows[1:]:
            cols = [td.get_text(' ', strip=True) for td in tr.find_all(['th', 'td'])]
            if len(cols) < (4 if has_vehicle_col else 3):
                continue
            if has_vehicle_col:
                time_raw, vehicle_type, area, road = cols[0], cols[1], cols[2], cols[3]
                mobile_name = f"Birmingham Mobile Library ({vehicle_type})"
                route_name = f"{day} ({vehicle_type})"
            else:
                time_raw, area, road = cols[0], cols[1], cols[2]
                mobile_name = 'Birmingham Mobile Library'
                route_name = day

            arr, dep = parse_time_range(time_raw)
            if not arr or not dep:
                continue

            addr = f"{road}, {area}, Birmingham"
            # Strip parenthetical notes for cleaner OSM geocoding when needed
            geo = geocoder.resolve(AUTHORITY_NAME, area, road, address=addr)
            geox = geo.get('geox', '')
            geoy = geo.get('geoy', '')
            pc = geo.get('postcode', '')
            if not geox or not geoy:
                clean_road = re.sub(r'\s*\([^)]*\)', '', road).strip()
                geo2 = geocoder.resolve(AUTHORITY_NAME, area, clean_road, address=f"{clean_road}, {area}, Birmingham")
                geox = geo2.get('geox', '')
                geoy = geo2.get('geoy', '')
                pc = geo2.get('postcode', '')

            stop_type = 'Private' if any(w in road.lower() for w in ['school', 'nursery', 'academy']) else 'Public'

            processed.append({
                'Local authority': AUTHORITY_NAME,
                'Local authority code': AUTHORITY_CODE,
                'Mobile name': mobile_name,
                'Route': route_name,
                'Community': area,
                'Stop': road,
                'Address': addr,
                'Postcode': pc,
                'GeoX': f"{float(geox):.5f}" if geox else '',
                'GeoY': f"{float(geoy):.5f}" if geoy else '',
                'Day': day,
                'Type': stop_type,
                'Arrival': arr,
                'Departure': dep,
                'Frequency': freq,
                'Start': start_dt,
                'End': end_dt,
                'Exceptions': '',
                'Timetable': TIMETABLE_URL,
            })

    geocoder.save_caches()
    create_mobile_library_file('birmingham.csv', processed)
    print(f"Saved {len(processed)} stops to data/birmingham.csv")


if __name__ == '__main__':
    run()
