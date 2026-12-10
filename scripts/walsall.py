"""
Walsall Metropolitan Borough Council Mobile Library Ingestion Script.
Harvests live timetable from https://go.walsall.gov.uk/walsall-libraries/our-libraries/mobile-library-services,
parses all 9 weekly and monthly Thursday tables, geocodes stops via Geocoder/Nominatim,
and outputs schema-compliant data/walsall.csv.
"""

import re
import urllib.request
from pathlib import Path
from bs4 import BeautifulSoup

from _common import create_mobile_library_file
from geocoder import Geocoder

AUTHORITY_NAME = 'Walsall'
AUTHORITY_CODE = 'E08000030'
SLUG = 'walsall'
TIMETABLE_URL = 'https://go.walsall.gov.uk/walsall-libraries/our-libraries/mobile-library-services'
RAW_DIR = Path('raw') / SLUG / '2026-12-09'
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
}

# Tables in document order on the Walsall page
TABLE_CONFIG = [
    ('Monday', 'Monday', 'FREQ=WEEKLY;INTERVAL=1', '2026-12-07'),
    ('Tuesday', 'Tuesday', 'FREQ=WEEKLY;INTERVAL=1', '2026-12-08'),
    ('Wednesday', 'Wednesday', 'FREQ=WEEKLY;INTERVAL=1', '2026-12-09'),
    ('First Thursday', 'Thursday', 'FREQ=MONTHLY;BYDAY=1TH', '2026-12-03'),
    ('Second Thursday', 'Thursday', 'FREQ=MONTHLY;BYDAY=2TH', '2026-12-10'),
    ('Third Thursday', 'Thursday', 'FREQ=MONTHLY;BYDAY=3TH', '2026-12-17'),
    ('Fourth Thursday', 'Thursday', 'FREQ=MONTHLY;BYDAY=4TH', '2026-12-24'),
    ('Thursday Afternoon', 'Thursday', 'FREQ=WEEKLY;INTERVAL=1', '2026-12-10'),
    ('Friday', 'Friday', 'FREQ=WEEKLY;INTERVAL=1', '2026-12-11'),
]
END_DATE = ''  # no end date published


def parse_time_str(t_str):
    """Convert '9:30', '11.30', '14:15' to 'HH:MM'."""
    s = t_str.strip().replace('.', ':')
    m = re.match(r'^(\d{1,2}):(\d{2})$', s)
    if not m:
        return ''
    return f"{int(m.group(1)):02d}:{int(m.group(2)):02d}"


def extract_community_and_query(location):
    """Extract locality name and a clean geocoding query from a Walsall stop string."""
    main_part = location.split(' - ')[0].strip()
    if ',' in main_part:
        parts = [p.strip() for p in main_part.split(',') if p.strip()]
        community = parts[-1]
        road = ', '.join(parts[:-1])
        return community, f"{road}, {community}, Walsall"
    # e.g. 'Old Hall School - Bentley Lane, Willenhall'
    if ' - ' in location:
        after_dash = location.split(' - ', 1)[1]
        sub_main = after_dash.split(' - ')[0].strip()
        if ',' in sub_main:
            parts = [p.strip() for p in sub_main.split(',') if p.strip()]
            community = parts[-1]
            return community, f"{main_part}, {sub_main}, Walsall"
    return 'Walsall', f"{main_part}, Walsall"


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
    tables = soup.find_all('table')

    geocoder = Geocoder()
    processed = []

    for idx, tbl in enumerate(tables):
        if idx >= len(TABLE_CONFIG):
            break
        route_name, day, freq, start_dt = TABLE_CONFIG[idx]
        for tr in tbl.find_all('tr')[1:]:
            cols = [' '.join(td.get_text(' ', strip=True).split()) for td in tr.find_all(['th', 'td'])]
            if len(cols) < 3:
                continue
            location, start_raw, finish_raw = cols[0], cols[1], cols[2]
            arr = parse_time_str(start_raw)
            dep = parse_time_str(finish_raw)
            if not arr or not dep or not location:
                continue

            community, query_addr = extract_community_and_query(location)
            geo = geocoder.resolve(AUTHORITY_NAME, community, location, address=query_addr)
            geox = geo.get('geox', '')
            geoy = geo.get('geoy', '')
            pc = geo.get('postcode', '')

            if not geox or not geoy:
                # Fallback: try street/locality without descriptive suffix
                short_loc = location.split(' - ')[0].strip()
                geo2 = geocoder.resolve(AUTHORITY_NAME, community, short_loc, address=f"{short_loc}, Walsall")
                geox = geo2.get('geox', '')
                geoy = geo2.get('geoy', '')
                pc = geo2.get('postcode', '')

            if not geox or not geoy:
                # Fallback 2: try just the road name with community='Walsall'
                road_only = location.split(' - ')[0].split(',')[0].strip()
                geo3 = geocoder.resolve(AUTHORITY_NAME, 'Walsall', road_only, address=f"{road_only}, Walsall")
                geox = geo3.get('geox', '')
                geoy = geo3.get('geoy', '')
                pc = geo3.get('postcode', '')

            processed.append({
                'Local authority': AUTHORITY_NAME,
                'Local authority code': AUTHORITY_CODE,
                'Mobile name': 'Walsall Mobile Library',
                'Route': route_name,
                'Community': community,
                'Stop': location,
                'Address': query_addr,
                'Postcode': pc,
                'GeoX': f"{float(geox):.5f}" if geox else '',
                'GeoY': f"{float(geoy):.5f}" if geoy else '',
                'Day': day,
                'Type': 'Public',
                'Arrival': arr,
                'Departure': dep,
                'Frequency': freq,
                'Start': start_dt,
                'End': END_DATE,
                'Exceptions': '',
                'Timetable': TIMETABLE_URL,
            })

    geocoder.save_caches()
    create_mobile_library_file('walsall.csv', processed)
    print(f"Saved {len(processed)} stops to data/walsall.csv")


if __name__ == '__main__':
    run()
