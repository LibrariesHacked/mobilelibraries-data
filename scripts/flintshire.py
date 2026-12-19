"""Flintshire's partial Connects-supported mobile library timetable."""

import argparse
import re
from datetime import datetime
from pathlib import Path

from bs4 import BeautifulSoup

import _common as c

AUTHORITY, CODE, SLUG = 'Flintshire', 'W06000005', 'flintshire'
VEHICLE = 'Flintshire Mobile Library'
COUNCIL_URL = 'https://www.flintshire.gov.uk/en/Resident/Contact-Us/Flintshire-Connects.aspx'
BBOX = (53.03, 53.38, -3.50, -2.95)
ROUTES = {
    'Week 1 — South West route (Tuesday stops)': ('Tuesday', 'Treuddyn'),
    'Week 2 — North West route (Tuesday stops)': ('Tuesday', 'Caerwys'),
    'Week 2 — North Coast route (Thursday stops)': ('Thursday', 'Talacre'),
}


def parse_page(html):
    """Parse every Connects table, requiring the council's dated route anchors."""
    page = BeautifulSoup(html, 'html.parser')
    text = page.get_text(' ', strip=True)
    if not re.search(r'3-week rota', text, re.I):
        raise ValueError('Flintshire source does not confirm the three-week rota')
    anchors = {}
    for day, place in ROUTES.values():
        matches = re.findall(
            rf'{re.escape(place)}\s*[—–-]\s*{day}\s+(\d{{1,2}}\s+\w+\s+\d{{4}})',
            text, re.I)
        dates = {datetime.strptime(value, '%d %B %Y').date() for value in matches}
        if len(dates) != 1:
            raise ValueError(f'Flintshire source needs one unambiguous dated {place} visit')
        anchor = dates.pop()
        if anchor.strftime('%A') != day:
            raise ValueError(f'Flintshire {place} visit conflicts with its weekday')
        anchors[place] = anchor
    if ((anchors['Treuddyn'] - anchors['Caerwys']).days % 21 != 14
            or (anchors['Talacre'] - anchors['Caerwys']).days % 21 != 2):
        raise ValueError('Flintshire dated visits conflict with the three-week rota')

    tables = {}
    for figure in page.find_all('figure'):
        caption = figure.find('figcaption')
        table = figure.find('table')
        if not caption or not table:
            continue
        title = caption.get_text(' ', strip=True)
        if re.search(r'Week \d+\s*[—–-].*route.*stops', title, re.I):
            if title not in ROUTES or title in tables:
                raise ValueError(f'Unexpected or duplicate Flintshire route table: {title}')
            tables[title] = table
    if set(tables) != set(ROUTES):
        raise ValueError('Flintshire source is missing a Connects route table')

    records = []
    for title, table in tables.items():
        day, place = ROUTES[title]
        rows = table.find_all('tr')
        if not rows or [cell.get_text(' ', strip=True) for cell in rows[0].find_all(['th', 'td'])] != [
                'Location', 'Arrival / Departure', 'Stop']:
            raise ValueError(f'Unexpected Flintshire table header: {title}')
        if len(rows) < 2:
            raise ValueError(f'Flintshire route contains no stops: {title}')
        for row in rows[1:]:
            cells = [cell.get_text(' ', strip=True) for cell in row.find_all(['td', 'th'])]
            if len(cells) != 3 or not all(cells):
                raise ValueError(f'Malformed Flintshire stop row: {title}')
            community, times, stop = cells
            parts = times.split('/')
            if len(parts) != 2 or not all(re.fullmatch(r'\d{1,2}:\d{2}', value.strip()) for value in parts):
                raise ValueError(f'Invalid Flintshire stop times: {times}')
            arrival, departure = (c.to_24h(value) for value in parts)
            try:
                start_time, end_time = (datetime.strptime(value, '%H:%M') for value in (arrival, departure))
            except ValueError as exc:
                raise ValueError(f'Invalid Flintshire stop times: {times}') from exc
            if start_time >= end_time:
                raise ValueError(f'Invalid Flintshire stop time order: {times}')
            records.append({'route': title.split(' route', 1)[0], 'day': day, 'community': community,
                            'stop': stop, 'arrival': arrival, 'departure': departure,
                            'start': anchors[place].isoformat()})
    return records


def main(source=None):
    today = datetime.now().strftime('%Y-%m-%d')
    raw_dir = c.ROOT / 'raw' / SLUG / today
    html = Path(source).read_text(encoding='utf-8') if source else c.save_raw(
        raw_dir, 'flintshire_connects.html', COUNCIL_URL)
    stops = parse_page(html)
    cache, session = c.load_geocache(), {}
    rows = []
    for stop in stops:
        lat, lon = c.geocode_place(AUTHORITY, stop['community'], stop['stop'], cache, session, BBOX)
        rows.append({'Local authority': AUTHORITY, 'Local authority code': CODE, 'Mobile name': VEHICLE,
                     'Route': stop['route'], 'Community': stop['community'], 'Stop': stop['stop'],
                     'Address': c.format_address(stop['stop'], stop['community'], AUTHORITY),
                     'GeoX': lon, 'GeoY': lat, 'Day': stop['day'], 'Type': 'Public',
                     'Arrival': stop['arrival'], 'Departure': stop['departure'],
                     'Frequency': 'FREQ=WEEKLY;INTERVAL=3', 'Start': stop['start'],
                     'Timetable': COUNCIL_URL})
    c.save_geocache(cache, session)
    c.create_mobile_library_file(f'{SLUG}.csv', rows)
    if not c.validate_dataset(c.DATA_OUTPUT / f'{SLUG}.csv'):
        raise ValueError('Flintshire dataset failed schema validation')
    c.update_service(CODE, has_mobile_service='Yes', status='Active Verified',
                     source_url=COUNCIL_URL, source_format='HTML tables (partial)',
                     notes=f'Partial coverage: {len(rows)} Connects-supported stops; school visits omitted. '
                           'Three-week cycle anchored to council-published resumption dates.')
    print('WARNING: Flintshire coverage is partial; school visits are not listed.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', help='Use an already archived council HTML page')
    main(parser.parse_args().source)
