"""Ingest Derbyshire's published, explicitly dated mobile-library timetables."""

import calendar
import csv
import logging
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urljoin, urlparse

import pdfplumber
import requests
from bs4 import BeautifulSoup

from _common import create_mobile_library_file
from geocoder import Geocoder

TIMETABLE_URL = 'https://www.derbyshire.gov.uk/leisure/libraries/services/mobile-libraries/mobile-libraries.aspx'
LOCAL_AUTHORITY = 'Derbyshire'
LOCAL_AUTHORITY_CODE = 'E10000007'
RAW_DIR = Path('raw/derbyshire')
MONTHS = {name.lower(): number for number in range(1, 13)
          for name in (calendar.month_name[number], calendar.month_abbr[number])}
DATE_RE = re.compile(r'\b(\d{1,2})(?:st|nd|rd|th)\b', re.IGNORECASE)
TITLE_RE = re.compile(r'Mobile Library Routes\s+(\d{4})', re.IGNORECASE)


def parse_time(value):
    match = re.fullmatch(r'(\d{1,2}):(\d{2})\s*(AM|PM)', value, re.IGNORECASE)
    if not match:
        raise ValueError(f'unrecognised time: {value!r}')
    hour, minute, meridiem = int(match[1]), int(match[2]), match[3].upper()
    if 13 <= hour <= 23 and meridiem == 'PM' and minute < 60:
        return f'{hour:02d}:{minute:02d}'
    return datetime.strptime(value, '%I:%M %p').strftime('%H:%M')


def download_timetables():
    """Fetch every linked timetable for the latest published year."""
    page = requests.get(TIMETABLE_URL, timeout=30)
    page.raise_for_status()
    links = set()
    for link in BeautifulSoup(page.content, 'html.parser').select('a[href]'):
        text = link.get_text(' ', strip=True)
        years = re.findall(r'\b20\d{2}\b', text)
        url = urljoin(page.url, link['href'])
        if 'mobile library routes' in text.lower() and years and urlparse(url).path.lower().endswith('.pdf'):
            links.add((int(years[-1]), url))
    if not links:
        raise ValueError('Derbyshire timetable page has no dated mobile library route PDFs')
    year = max(item[0] for item in links)
    if year < date.today().year:
        raise ValueError(f'Derbyshire timetables end in {year}; a current timetable is required')
    urls = sorted(url for linked_year, url in links if linked_year == year)
    names = [Path(urlparse(url).path).name for url in urls]
    if len(set(names)) != len(names):
        raise ValueError('Derbyshire timetable links have duplicate filenames')
    directory = RAW_DIR / date.today().isoformat()
    directory.mkdir(parents=True, exist_ok=True)
    paths = []
    for url, name in zip(urls, names):
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        path = directory / name
        path.write_bytes(response.content)
        paths.append(path)
    return year, paths


def parse_timetable(path, expected_year=None):
    """Read all stop rows and collect source conflicts without guessing corrections."""
    rows, errors = [], []
    with pdfplumber.open(path) as pdf:
        title = TITLE_RE.search(pdf.pages[0].extract_text() or '')
        if not title:
            raise ValueError(f'{path}: timetable year not found')
        year = int(title.group(1))
        if expected_year is not None and year != expected_year:
            raise ValueError(f'{path}: timetable year {year} does not match linked year {expected_year}')
        for page_number, page in enumerate(pdf.pages, 1):
            found = False
            for table in page.find_tables():
                extracted = table.extract()
                if not extracted:
                    continue
                header = [' '.join((cell or '').split()) for cell in extracted[0]]
                indexes = [i for i, cell in enumerate(header) if cell]
                headings = [header[i].lower() for i in indexes]
                if not headings or headings[0] != 'week':
                    continue
                found = True
                if (headings[:6] != ['week', 'place', 'location', 'day', 'arrive', 'depart']
                        or not headings[6:] or any(name not in MONTHS for name in headings[6:])):
                    raise ValueError(f'{path}, page {page_number}: unexpected timetable headings {headings}')
                table_rows = []
                for raw in extracted[1:]:
                    cells = [' '.join(part for cell in raw[start:end]
                                      if (part := ' '.join((cell or '').split())))
                             for start, end in zip(indexes, indexes[1:] + [len(header)])]
                    if not any(cells):
                        continue
                    if not cells[0] and cells[2] and not any(cells[:2] + cells[3:]) and table_rows:
                        table_rows[-1][2] += ' ' + cells[2]
                    else:
                        table_rows.append(cells)
                for cells in table_rows:
                    label = f'{path.name}, page {page_number}: {cells[1]} - {cells[2]}'
                    try:
                        week, place, location, day, arrival, departure = cells[:6]
                        if week not in {'1', '2', '3', '4'} or not re.search(r'\([SN]\)$', place):
                            raise ValueError('unrecognised week or vehicle')
                        if day not in list(calendar.day_name) or not location:
                            raise ValueError('missing or invalid stop or weekday')
                        arrival = parse_time(arrival)
                        departure = parse_time(departure)
                        if departure <= arrival:
                            errors.append(f'{label}: departure {departure} is not after arrival {arrival}')
                        visits = []
                        for month, value in zip(headings[6:], cells[6:]):
                            if value.lower() == 'no service':
                                continue
                            matches = DATE_RE.findall(value)
                            if not matches or DATE_RE.sub('', value).strip(' ,;'):
                                raise ValueError(f'unrecognised {month} dates: {value!r}')
                            for number in matches:
                                visit = date(year, MONTHS[month], int(number))
                                if visit.strftime('%A') != day:
                                    errors.append(f'{label}: {visit.isoformat()} is not a {day}')
                                visits.append(visit)
                        rows.append({
                            'week': week, 'place': place, 'location': location, 'day': day,
                            'arrival': arrival, 'departure': departure, 'visits': visits,
                        })
                    except (ValueError, IndexError) as exc:
                        raise ValueError(f'{label}: {exc}') from exc
            if not found:
                raise ValueError(f'{path.name}, page {page_number}: no timetable table found')
    if not rows and not errors:
        errors.append(f'{path.name}: no timetable stops found')
    return rows, errors


def make_schedules(rows):
    """Represent the listed dates exactly, retaining the source's stop and times."""
    grouped = {}
    for row in rows:
        key = tuple(row[name] for name in ('week', 'place', 'location', 'day', 'arrival', 'departure'))
        visits = grouped.setdefault(key, set())
        if visits.intersection(row['visits']):
            raise ValueError(f'Derbyshire timetable repeats visits for {row["place"]} - {row["location"]}')
        visits.update(row['visits'])
    schedules = []
    for (week, place, location, day, arrival, departure), visits in grouped.items():
        if not visits:
            raise ValueError(f'Derbyshire timetable has no dated visits for {place} - {location}')
        by_day = {}
        for visit in sorted(visits):
            by_day.setdefault(visit.strftime('%A'), []).append(visit)
        community = re.sub(r'\s*\([SN]\)$', '', place)
        for actual_day, dates in by_day.items():
            interval = 4 if all((visit - dates[0]).days % 28 == 0 for visit in dates) else 1
            slots = (dates[-1] - dates[0]).days // (interval * 7)
            exceptions = [dates[0] + timedelta(weeks=interval * i) for i in range(slots + 1)
                          if dates[0] + timedelta(weeks=interval * i) not in visits]
            schedules.append({
                'Local authority': LOCAL_AUTHORITY, 'Local authority code': LOCAL_AUTHORITY_CODE,
                'Mobile name': 'South Mobile (Long Eaton)' if place.endswith('(S)') else 'North Mobile (Buxton)',
                'Route': f'Week {week} - {day}', 'Community': community, 'Stop': location,
                'Address': f'{location}, {community}, Derbyshire', 'Day': actual_day, 'Type': 'Public',
                'Arrival': arrival, 'Departure': departure, 'Frequency': f'FREQ=WEEKLY;INTERVAL={interval}',
                'Start': dates[0].isoformat(), 'End': dates[-1].isoformat(),
                'Exceptions': ','.join(visit.isoformat() for visit in exceptions), 'Timetable': TIMETABLE_URL,
            })
    return schedules


def run():
    rows, errors = [], []
    year, paths = download_timetables()
    for path in paths:
        parsed, problems = parse_timetable(path, year)
        rows.extend(parsed)
        errors.extend(problems)
    report = paths[0].parent / 'source_issues.csv'
    with report.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['source_issue'])
        writer.writerows([[issue] for issue in errors])
    if errors:
        logging.warning('Derbyshire has %d questionable source rows or dates; see %s', len(errors), report)
    stops = make_schedules(rows)
    if not stops or not any(date.fromisoformat(stop['End']) >= date.today() for stop in stops):
        raise ValueError('Derbyshire timetable has no current or future dated visits')
    geocoder = Geocoder()
    locations = {}
    for stop in stops:
        key = (stop['Community'], stop['Stop'])
        if key not in locations:
            locations[key] = geocoder.resolve(LOCAL_AUTHORITY, *key, address=stop['Address'])
        location = locations[key]
        stop.update({'GeoX': location.get('geox', ''), 'GeoY': location.get('geoy', ''),
                     'Postcode': location.get('postcode', '')})
    geocoder.save_caches()
    create_mobile_library_file('derbyshire.csv', stops)
    print(f'Extracted {len(stops)} dated Derbyshire records.')


if __name__ == '__main__':
    run()
