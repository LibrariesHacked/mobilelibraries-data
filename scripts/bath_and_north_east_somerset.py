"""
Dedicated Bath and North East Somerset (B&NES) Mobile Library Extractor.
Pulls recurring mobile library timetables and venues from the live WordPress /
Tribe Events calendar REST API, geocodes stops via Geocoder reference cache,
and outputs schema-compliant mobile library stops.
"""

import html
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

from _common import create_mobile_library_file
from geocoder import Geocoder, normalise_key

RAW_JSON = Path(__file__).resolve().parent.parent / 'raw' / 'bath_and_north_east_somerset' / '2026-11-18' / 'tribe_events.json'
KML_RAW = Path(__file__).resolve().parent.parent / 'raw' / 'bath_and_north_east_somerset' / '2026-12-09' / 'banes_stops.kml'
KML_URL = 'https://www.google.com/maps/d/kml?mid=1nsplbNT_uUf8P23Aw9JSUUipoPsvv2o&forcekml=1'
LOCAL_AUTHORITY = 'Bath and North East Somerset'
LOCAL_AUTHORITY_CODE = 'E06000022'
TIMETABLE_URL = 'https://baneslibraries.co.uk/visit-our-libraries/mobile-library/'


def _norm_kml_time(t_str, ap):
    h, m = map(int, re.split(r'[:.]', t_str))
    if ap == 'pm' and h < 12:
        h += 12
    elif ap == 'am' and h == 12:
        # Handle council typo such as "11.30-12.15am" meaning 12:15pm
        pass
    return f"{h:02d}:{m:02d}"


def load_official_kml_coords():
    """Fetch/cache B&NES map points, keyed by stop name and full visit time."""
    KML_RAW.parent.mkdir(parents=True, exist_ok=True)
    if not KML_RAW.exists():
        req = urllib.request.Request(KML_URL, headers={'User-Agent': 'Mozilla/5.0'})
        kml_text = urllib.request.urlopen(req, timeout=20).read().decode('utf-8', errors='ignore')
        KML_RAW.write_text(kml_text, encoding='utf-8')
    else:
        kml_text = KML_RAW.read_text(encoding='utf-8')

    root = ET.fromstring(kml_text)
    ns = {'k': 'http://www.opengis.net/kml/2.2'}
    matches = {}
    for pm in root.findall('.//k:Placemark', ns):
        desc = pm.findtext('k:description', '', ns).strip()
        coords_raw = pm.findtext('.//k:coordinates', '', ns).strip().split(',')
        if len(coords_raw) < 2:
            continue
        lon_s = f"{float(coords_raw[0]):.5f}"
        lat_s = f"{float(coords_raw[1]):.5f}"
        m = re.search(r'(\d{1,2}[:.]\d{2}|\d{1,2})\s*(am|pm)?\s*-\s*(\d{1,2}[:.]\d{2})\s*(am|pm)', desc, re.I)
        day_m = re.search(r'(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday)', desc, re.I)
        if not (m and day_m):
            continue
        t1, ap1, t2, ap2 = m.group(1), (m.group(2) or '').lower(), m.group(3), m.group(4).lower()
        if ':' not in t1 and '.' not in t1:
            t1 += ':00'
        if not ap1:
            h1 = int(re.split(r'[:.]', t1)[0])
            ap1 = 'am' if 9 <= h1 < 12 and ap2 == 'pm' else ap2
        arr = _norm_kml_time(t1, ap1)
        dep = _norm_kml_time(t2, ap2)
        day_n = day_m.group(1).title()
        name = normalise_key(pm.findtext('k:name', '', ns))
        if name:
            matches.setdefault((name, day_n, arr, dep), set()).add((lon_s, lat_s))
    return {key: next(iter(coords)) for key, coords in matches.items() if len(coords) == 1}


def run():
    """Deduplicate B&NES Tribe Events JSON stops, geocode them, and write data/bath_and_north_east_somerset.csv."""
    geocoder = Geocoder()
    events = json.loads(RAW_JSON.read_text(encoding='utf-8'))

    stops_dict = {}

    for e in events:
        title = html.unescape(e.get('title', '')).strip()
        venue = e.get('venue', {})
        venue_name = html.unescape(venue.get('venue', '')).strip()
        addr = venue.get('address', '').strip()
        city = venue.get('city', '').strip()
        zip_code = venue.get('zip', '').strip()

        start_dt = e.get('start_date')
        end_dt = e.get('end_date')
        if not start_dt or not end_dt:
            continue

        dt = datetime.strptime(start_dt, '%Y-%m-%d %H:%M:%S')
        end_obj = datetime.strptime(end_dt, '%Y-%m-%d %H:%M:%S')

        day_name = dt.strftime('%A')
        arr = dt.strftime('%H:%M')
        dep = end_obj.strftime('%H:%M')

        # Clean location details
        # e.g. title: "Manor Park, Writhlington"
        if ',' in title:
            stop_name, comm_name = [p.strip() for p in title.split(',', 1)]
        else:
            stop_name = venue_name or title
            comm_name = city or title

        key = (comm_name, stop_name, day_name, arr, dep)
        if key not in stops_dict:
            stops_dict[key] = {
                'community': comm_name,
                'stop': stop_name,
                'address': f"{addr}, {comm_name}, Bath & North East Somerset".strip(', '),
                # Require full two-part UK postcode (outcode + incode)
                'postcode': zip_code if len(zip_code.split()) == 2 else '',
                'day': day_name,
                'arrival': arr,
                'departure': dep,
                'start': dt.strftime('%Y-%m-%d')
            }

    kml_full = load_official_kml_coords()
    stops = []
    kml_matched = 0
    print(f"Extracted {len(stops_dict)} distinct stops for B&NES.")

    for item in sorted(stops_dict.values(), key=lambda x: (x['day'], x['arrival'])):
        comm = item['community']
        stop_name = item['stop']
        pc = item['postcode']

        kml_coords = kml_full.get((normalise_key(stop_name), item['day'], item['arrival'], item['departure']))
        if kml_coords:
            geox, geoy = kml_coords
            geocoder.remember_stop(LOCAL_AUTHORITY, comm, stop_name, geox, geoy,
                                   source='council_gis', source_url=KML_URL)
            kml_matched += 1
        geo = geocoder.resolve(LOCAL_AUTHORITY, comm, stop_name, postcode=pc)
        geox = geo.get('geox', '')
        geoy = geo.get('geoy', '')
        resolved_pc = geo.get('postcode') or pc

        stops.append({
            'Local authority': LOCAL_AUTHORITY,
            'Local authority code': LOCAL_AUTHORITY_CODE,
            'Mobile name': 'Mobile Library',
            'Route': f"Fortnightly - {item['day']}",
            'Community': comm,
            'Stop': stop_name,
            'Address': item['address'],
            'Postcode': resolved_pc if len(resolved_pc.split()) == 2 else '',
            'GeoX': geox,
            'GeoY': geoy,
            'Day': item['day'],
            'Type': 'Public',
            'Arrival': item['arrival'],
            'Departure': item['departure'],
            'Frequency': 'FREQ=WEEKLY;INTERVAL=2',
            'Start': item['start'],
            'End': '',
            'Exceptions': '',
            'Timetable': TIMETABLE_URL
        })

    geocoder.save_caches()
    create_mobile_library_file('bath_and_north_east_somerset.csv', stops)
    print(f"Saved {len(stops)} stops to data/bath_and_north_east_somerset.csv")


if __name__ == '__main__':
    run()
