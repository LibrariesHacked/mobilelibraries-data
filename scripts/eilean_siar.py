"""Extract approximate area visits from Western Isles Libraries' 2026 calendars."""

import calendar
from collections import defaultdict
from datetime import date
from pathlib import Path

import pdfplumber

import _common as c

AUTHORITY, CODE, SLUG = 'Eilean Siar', 'S12000013', 'eilean_siar'
INDEX_URL = 'https://www.wilibraries.org.uk/Mobile-Library'
RAW_DIR = c.ROOT / 'raw' / SLUG / '2026-12-19'
SOURCES = (
    ('Lewis & Harris Mobile Library', 'lewis_harris_jan_jun_2026.pdf', 1, 'https://www.wilibraries.org.uk/Files/28/ViewPDF'),
    ('Lewis & Harris Mobile Library', 'lewis_harris_jul_dec_2026.pdf', 7, 'https://www.wilibraries.org.uk/Files/25/ViewPDF'),
    ('Uist Mobile Library', 'uist_jan_jun_2026.pdf', 1, 'https://www.wilibraries.org.uk/Files/29/ViewPDF'),
    ('Uist Mobile Library', 'uist_jul_dec_2026.pdf', 7, 'https://www.wilibraries.org.uk/Files/27/ViewPDF'),
)
NO_SERVICE = (0.305, 0.238, 0.246, 0.0)


def _distance(first, second):
    return max(abs(a - b) for a, b in zip(first, second))


def parse_calendar(path, year, first_month, mobile, url):
    """Read each coloured calendar cell as a dated, unlocated area visit."""
    with pdfplumber.open(path) as pdf:
        if len(pdf.pages) != 2:
            raise ValueError(f'Unexpected Eilean Siar PDF page count: {path}')
        page = pdf.pages[1]
        words = page.extract_words()
        legend = {}
        for rect in page.rects:
            if not (rect['top'] > 500 and 12 < rect['height'] < 30 and rect['width'] > 15):
                continue
            label = ' '.join(word['text'] for word in words
                             if word['x0'] >= rect['x0'] - 2 and word['x1'] <= rect['x1'] + 2
                             and rect['top'] - 3 <= word['top'] <= rect['bottom'])
            if label:
                colour = tuple(rect['non_stroking_color'])
                if colour in legend:
                    raise ValueError(f'Duplicate Eilean Siar calendar colour: {path}')
                legend[colour] = label
        expected = 10 if 'Lewis' in mobile else 12
        if len(legend) != expected:
            raise ValueError(f'Unexpected Eilean Siar calendar legend in {path}: {len(legend)} areas')

        cells = defaultdict(list)
        for rect in page.rects:
            if not (rect['top'] < 470 and 18 < rect['width'] < 21 and 8 < rect['height'] < 21):
                continue
            colour = tuple(rect['non_stroking_color'])
            if _distance(colour, NO_SERVICE) < 0.015:
                continue
            best = min(legend, key=lambda value: _distance(colour, value))
            if _distance(colour, best) >= 0.015:
                raise ValueError(f'Unknown Eilean Siar calendar colour in {path}: {colour}')
            x, y = rect['x0'], rect['top']
            column = max(0, min(2, int((x + 15) // 257)))
            weekday = round((x - (19.5 + 257 * column)) / 31.7)
            row = 0 if y < 260 else 1
            week = round((y - (105.5 + 222 * row)) / 22.3)
            month = first_month + column + 3 * row
            weeks = calendar.Calendar(firstweekday=6).monthdayscalendar(year, month)
            if (not 0 <= weekday <= 6 or not 0 <= week < len(weeks)
                    or abs(x - (19.5 + 257 * column + 31.7 * weekday)) >= 4
                    or abs(y - (105.5 + 222 * row + 22.3 * week)) >= 4
                    or not weeks[week][weekday]):
                raise ValueError(f'Unrecognised Eilean Siar calendar cell in {path}: ({x}, {y})')
            visit = date(year, month, weeks[week][weekday])
            cells[visit].append((rect['height'], legend[best]))

    visits = []
    for visit, shapes in sorted(cells.items()):
        full = [area for height, area in shapes if height > 15]
        upper = [area for height, area in shapes if height <= 15]
        if len(full) != 1 or len(upper) > 1 or (upper and upper[0] == full[0]):
            raise ValueError(f'Ambiguous Eilean Siar calendar cell for {visit}: {shapes}')
        parts = [(upper[0], '09:00', '13:00'), (full[0], '13:00', '17:00')] if upper else [
            (full[0], '09:00', '17:00')]
        for area, arrival, departure in parts:
            visits.append({'Local authority': AUTHORITY, 'Local authority code': CODE,
                           'Mobile name': mobile,
                           'Route': f"Area: {area}{' (morning)' if departure == '13:00' else ''}",
                           'Community': area,
                           'Stop': f'{area} (area visit)', 'Day': visit.strftime('%A'),
                           'Type': 'Dynamic', 'Arrival': arrival, 'Departure': departure,
                           'Frequency': 'FREQ=WEEKLY;INTERVAL=1', 'Start': visit.isoformat(),
                           'End': visit.isoformat(), 'Timetable': url})
    if not visits:
        raise ValueError(f'No Eilean Siar visits in {path}')
    return visits


def main():
    if date.today() > date(2026, 12, 31):
        raise ValueError('Eilean Siar calendars end in 2026; archive a newer timetable before refreshing')
    historical, current = [], []
    for mobile, filename, month, url in SOURCES:
        visits = parse_calendar(RAW_DIR / filename, 2026, month, mobile, url)
        (historical if month == 1 else current).extend(visits)
    historical, current = compress_visits(historical), compress_visits(current)
    c.write_mobile_library_file(RAW_DIR / 'historical_area_visits_jan_jun_2026.csv', historical)
    candidate = c.DATA_OUTPUT / f'.{SLUG}.candidate.csv'
    try:
        c.write_mobile_library_file(candidate, current)
        if not c.validate_dataset(candidate):
            raise ValueError('Eilean Siar dataset failed schema validation')
        candidate.replace(c.DATA_OUTPUT / f'{SLUG}.csv')
    finally:
        candidate.unlink(missing_ok=True)
    c.update_service(CODE, has_mobile_service='Yes', status='Active Verified', confidence='High',
                     source_url=INDEX_URL, source_format='PDF area calendars',
                     notes='Partial coverage: area visits are not individual stops. Locations are unknown; '
                           '09:00-17:00 full-day hours and 09:00-13:00 / 13:00-17:00 split-day hours are assumed. '
                           'The upper calendar colour is assumed to be morning. Calendars end in 2026.')
    print(f'Eilean Siar: {len(current)} area schedules; times and split-day order are assumed.')


def compress_visits(visits):
    """Group dates only where the schema's stop and time identity is identical."""
    groups = defaultdict(list)
    for row in visits:
        key = tuple(row[field] for field in ('Mobile name', 'Route', 'Stop', 'Day', 'Arrival', 'Departure'))
        groups[key].append(row)
    schedules = []
    for rows in groups.values():
        schedule = c.exact_weekly_schedule([date.fromisoformat(row['Start']) for row in rows])
        schedules.append({**rows[0], 'Frequency': schedule['frequency'], 'Start': schedule['start'],
                          'End': schedule['end'], 'Exceptions': schedule['exceptions']})
    return schedules


if __name__ == '__main__':
    main()
