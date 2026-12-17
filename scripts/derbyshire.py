"""
Dedicated Derbyshire Mobile Library Timetable Parser.
Parses 4-week rotating timetables (North & South mobiles) from the official PDF
(https://www.derbyshire.gov.uk/leisure/libraries/services/mobile-libraries/mobile-libraries.aspx,
cached at raw/derbyshire/2026-11-18/mobile-library-routes.pdf), resolves coordinates
via Geocoder reference cache, and writes schema-compliant data to data/derbyshire.csv.
"""

import csv
import re
from datetime import date
from pathlib import Path
import pdfplumber

from _common import create_mobile_library_file
from geocoder import Geocoder

RAW_PDF = Path(__file__).resolve().parent.parent / 'raw' / 'derbyshire' / '2026-11-18' / 'mobile-library-routes.pdf'
TIMETABLE_URL = 'https://www.derbyshire.gov.uk/leisure/libraries/services/mobile-libraries/mobile-libraries.aspx'
LOCAL_AUTHORITY = 'Derbyshire'
LOCAL_AUTHORITY_CODE = 'E10000007'

# Matches 12-hour times such as '10:45 AM' or '1:30pm'
TIME_AMPM_RE = re.compile(r'(\d{1,2}):(\d{2})\s*(AM|PM)', re.IGNORECASE)

# Visit-date cells such as '22nd' or '2nd;' sit under the SEPT/OCT/NOV/DEC column headings
VISIT_DATE_RE = re.compile(r'^(\d{1,2})(?:st|nd|rd|th);?$')
MONTH_HEADINGS = {'SEPT': 9, 'OCT': 10, 'NOV': 11, 'DEC': 12}
TITLE_YEAR_RE = re.compile(r'Mobile Library Routes (\d{4})')


def parse_ampm_to_24h(time_str):
    """Convert a 12-hour AM/PM time string into 24-hour 'HH:MM', or '' if unparsed."""
    m = TIME_AMPM_RE.search(time_str.strip())
    if not m:
        return ''
    hours = int(m.group(1))
    minutes = int(m.group(2))
    meridiem = m.group(3).upper()

    # Sometimes PDF has typo like '13:20 PM' which is already 24h
    if hours > 12:
        return f"{hours:02d}:{minutes:02d}"

    if meridiem == 'PM' and hours != 12:
        hours += 12
    elif meridiem == 'AM' and hours == 12:
        hours = 0
    return f"{hours:02d}:{minutes:02d}"


def earliest_visit_date(page, row_bbox, month_x, year):
    """Earliest dated visit listed in a stop's row, with the month taken from the column heading it sits under."""
    visits = []
    for word in page.crop(row_bbox).extract_words():
        m = VISIT_DATE_RE.match(word['text'])
        if m and word['x0'] > min(month_x.values()) - 30:
            x = (word['x0'] + word['x1']) / 2
            heading = min(month_x, key=lambda h: abs(month_x[h] - x))
            visits.append(date(year, MONTH_HEADINGS[heading], int(m.group(1))))
    return min(visits).isoformat() if visits else ''


def run():
    """Extract Derbyshire stops from the raw PDF, geocode them, and write data/derbyshire.csv."""
    geocoder = Geocoder()
    stops = []

    with pdfplumber.open(RAW_PDF) as pdf:
        year = int(TITLE_YEAR_RE.search(pdf.pages[0].extract_text()).group(1))
        for page_idx, page in enumerate(pdf.pages):
            for table in page.find_tables():
                month_x = {}
                for row, table_row in zip(table.extract(), table.rows):
                    cells = [c.strip() for c in row if c and c.strip()]
                    if 'SEPT' in cells:
                        month_x = {w['text']: (w['x0'] + w['x1']) / 2 for w in page.crop(table_row.bbox).extract_words() if w['text'] in MONTH_HEADINGS}
                    # Stop row format: ['2', 'Ambergate (S)', 'Railway Station Car Park', 'Tuesday', '10:45 AM', '12:15 PM', ...]
                    if len(cells) >= 6 and ('AM' in cells[4] or 'PM' in cells[4]):
                        week_num = cells[0]
                        place_raw = cells[1]
                        location = cells[2]
                        day = cells[3]
                        arr_raw = cells[4]
                        dep_raw = cells[5]

                        # Detect mobile from place tag e.g. 'Ambergate (S)' or 'Ashover (N)'
                        mobile_name = 'South Mobile (Long Eaton)' if '(S)' in place_raw else ('North Mobile (Buxton)' if '(N)' in place_raw else 'Mobile Library')
                        # Remove trailing (S)/(N) vehicle marker from the community name
                        community = re.sub(r'\s*\([SN]\)', '', place_raw).strip()
                        route = f"Week {week_num} - {day}"

                        arr = parse_ampm_to_24h(arr_raw)
                        dep = parse_ampm_to_24h(dep_raw)

                        # Geocode
                        geo = geocoder.resolve(LOCAL_AUTHORITY, community, location)
                        geox = geo.get('geox', '')
                        geoy = geo.get('geoy', '')
                        postcode = geo.get('postcode', '')

                        address = f"{location}, {community}, Derbyshire"

                        stops.append({
                            'Local authority': LOCAL_AUTHORITY,
                            'Local authority code': LOCAL_AUTHORITY_CODE,
                            'Mobile name': mobile_name,
                            'Route': route,
                            'Community': community,
                            'Stop': location,
                            'Address': address,
                            'Postcode': postcode,
                            'GeoX': geox,
                            'GeoY': geoy,
                            'Day': day,
                            'Type': 'Public',
                            'Arrival': arr,
                            'Departure': dep,
                            'Frequency': 'FREQ=WEEKLY;INTERVAL=4',
                            'Start': earliest_visit_date(page, table_row.bbox, month_x, year),
                            'End': '',
                            'Exceptions': '',
                            'Timetable': TIMETABLE_URL
                        })

    geocoder.save_caches()
    print(f"Extracted {len(stops)} stops for Derbyshire.")
    create_mobile_library_file('derbyshire.csv', stops)


if __name__ == '__main__':
    run()
