"""
Leicester City Council Children's BookBus Ingestion Script.
Harvests live timetable from https://libraries.leicester.gov.uk/-/children-s-book-bus,
parses all weekly stops (Monday-Thursday), geocodes stops via Geocoder/Nominatim,
and outputs schema-compliant data/leicester.csv.
"""

import re
import urllib.request
from pathlib import Path
from bs4 import BeautifulSoup

from _common import create_mobile_library_file
from geocoder import Geocoder

AUTHORITY_NAME = 'Leicester'
AUTHORITY_CODE = 'E06000016'
SLUG = 'leicester'
TIMETABLE_URL = 'https://libraries.leicester.gov.uk/-/children-s-book-bus'
RAW_DIR = Path('raw') / SLUG / '2026-12-09'
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
}

DAY_START = {
    'Monday': '2026-12-07',
    'Tuesday': '2026-12-08',
    'Wednesday': '2026-12-09',
    'Thursday': '2026-12-10',
}
END_DATE = ''  # no end date published


def parse_time_str(t_str):
    """Convert '3pm', '3:20pm', '7:pm' to 'HH:MM'."""
    s = t_str.strip().lower().replace(':', ' ').split()
    raw = t_str.strip().lower()
    m = re.match(r'^(\d{1,2})(?::(\d{2})|:)?\s*(am|pm)$', raw)
    if not m:
        return ''
    h = int(m.group(1))
    mins = int(m.group(2)) if m.group(2) else 0
    ampm = m.group(3)
    if ampm == 'pm' and h < 12:
        h += 12
    elif ampm == 'am' and h == 12:
        h = 0
    return f"{h:02d}:{mins:02d}"


def parse_time_range(raw):
    """Parse '3pm - 3:20pm' or '6:40pm - 7:pm'."""
    parts = [p.strip() for p in raw.split('-')]
    if len(parts) < 2:
        return '', ''
    return parse_time_str(parts[0]), parse_time_str(parts[1])


def run():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    raw_file = RAW_DIR / 'bookbus_timetable.html'
    if not raw_file.exists():
        req = urllib.request.Request(TIMETABLE_URL, headers=HEADERS)
        html = urllib.request.urlopen(req, timeout=20).read().decode('utf-8', errors='ignore')
        raw_file.write_text(html, encoding='utf-8')
    else:
        html = raw_file.read_text(encoding='utf-8')

    soup = BeautifulSoup(html, 'html.parser')
    table = soup.find('table')
    if not table:
        raise RuntimeError('No timetable table found on Leicester BookBus page')

    geocoder = Geocoder()
    processed = []
    current_day = ''

    for tr in table.find_all('tr')[1:]:
        cols = [' '.join(td.get_text(' ', strip=True).split()) for td in tr.find_all(['th', 'td'])]
        if len(cols) < 3:
            continue
        day_col, time_raw, stop_raw = cols[0], cols[1], cols[2]
        if day_col:
            current_day = day_col
        if not current_day or current_day not in DAY_START:
            continue

        arr, dep = parse_time_range(time_raw)
        if not arr or not dep:
            continue

        community = 'Leicester'
        addr = f"{stop_raw}, Leicester"
        geo = geocoder.resolve(AUTHORITY_NAME, community, stop_raw, address=addr)
        geox = geo.get('geox', '')
        geoy = geo.get('geoy', '')
        pc = geo.get('postcode', '')

        # Fallback: if 'Road A / Road B' fails, try Road A alone
        if (not geox or not geoy) and '/' in stop_raw:
            primary_road = stop_raw.split('/')[0].strip()
            geo2 = geocoder.resolve(AUTHORITY_NAME, community, primary_road, address=f"{primary_road}, Leicester")
            geox = geo2.get('geox', '')
            geoy = geo2.get('geoy', '')
            pc = geo2.get('postcode', '')

        if not geox or not geoy:
            clean_stop = re.sub(r'\s*\([^)]*\)', '', stop_raw).strip()
            geo3 = geocoder.resolve(AUTHORITY_NAME, community, clean_stop, address=f"{clean_stop}, Leicester")
            geox = geo3.get('geox', '')
            geoy = geo3.get('geoy', '')
            pc = geo3.get('postcode', '')

        processed.append({
            'Local authority': AUTHORITY_NAME,
            'Local authority code': AUTHORITY_CODE,
            'Mobile name': "Leicester Children's BookBus",
            'Route': current_day,
            'Community': community,
            'Stop': stop_raw,
            'Address': addr,
            'Postcode': pc,
            'GeoX': f"{float(geox):.5f}" if geox else '',
            'GeoY': f"{float(geoy):.5f}" if geoy else '',
            'Day': current_day,
            'Type': 'Public',
            'Arrival': arr,
            'Departure': dep,
            'Frequency': 'FREQ=WEEKLY;INTERVAL=1',
            'Start': DAY_START[current_day],
            'End': END_DATE,
            'Exceptions': '',
            'Timetable': TIMETABLE_URL,
        })

    geocoder.save_caches()
    create_mobile_library_file('leicester.csv', processed)
    print(f"Saved {len(processed)} stops to data/leicester.csv")


if __name__ == '__main__':
    run()
