"""
Dedicated Lincolnshire Mobile Library Timetable Parser (Lincolnshire County Council).
Parses community stop timetables across all 20 route PDF files (Better/GLL partnership,
sourced from https://www.better.org.uk/library/lincolnshire/accessibility/mobile-library),
resolves coordinates via Geocoder reference cache, and writes schema-compliant data to data/lincolnshire.csv.

Each PDF row gives a stop, its van, a day/rota-week/time cell and the real visit dates for
each month of the year. `start` is the earliest listed visit date on the stop's day.
"""

import re
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
import pdfplumber

from _common import create_mobile_library_file, save_raw
from geocoder import Geocoder

RAW_ROOT = Path(__file__).resolve().parent.parent / 'raw' / 'lincolnshire'
PDF_BASE_URL = 'https://prism.librarymanagementcloud.co.uk/lincolnshire/assets/-/docs/mobile_timetables/'
TIMETABLE_URL = 'https://www.better.org.uk/library/lincolnshire/accessibility/mobile-library'
LOCAL_AUTHORITY = 'Lincolnshire'
LOCAL_AUTHORITY_CODE = 'E10000019'

DAYS = {'mon': 'Monday', 'tue': 'Tuesday', 'wed': 'Wednesday', 'thu': 'Thursday', 'fri': 'Friday',
        'sat': 'Saturday', 'sun': 'Sunday'}

# Day name, optional rota week(s) ("2", "1&3", "1 & 3") and arrival-departure times ("1500" is a typo for 15:00)
ENTRY_RE = re.compile(
    r'(Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*\s*(\d(?:\s*&\s*\d)?)?\s*(\d{1,2}[:.]?\d{2})\s*[-–]\s*(\d{1,2}[:.]?\d{2})',
    re.IGNORECASE
)

# SOURCE_CORRECTIONS: the listed dates of these stops all fall one weekday after the labelled day,
# but the stop sits geographically and in the time sequence with the other stops of that van/rota week
# on the labelled day (Faldingworth, Fishtoft, Fotherby and Torksey routes), and no van runs a
# Saturday route. The labelled day is kept and the dates shifted back.
# Keyed by (location text, labelled day) -> days to add to the listed dates.
SOURCE_CORRECTIONS = {
    ('Faldingworth – Pre School', 'Wednesday'): -1,
    ('Fishtoft - Red Cow Public House', 'Wednesday'): -1,
    ('Fotherby – Outside Fotherby House', 'Friday'): -1,
    ('Torksey Lock - Little London Park', 'Tuesday'): -1,
}


def normalise_time(t_str):
    """Turn 'H:MM', 'H.MM' or 'HMM' into zero-padded 'HH:MM'."""
    digits = re.sub(r'\D', '', t_str)
    if len(digits) not in (3, 4):
        raise ValueError(f"Unparseable time {t_str!r}")
    return f"{int(digits[:-2]):02d}:{digits[-2:]}"


def read_pdf_rows(pdf_file):
    """Read the table rows of one PDF: location, service, day/time text and the date text of each month."""
    rows = []
    with pdfplumber.open(pdf_file) as pdf:
        for page in pdf.pages:
            x_cols = sorted(set(round(r['x0'], 1) for r in page.rects if r['height'] > 20))
            distinct_x = []
            for x in x_cols:
                if not distinct_x or x - distinct_x[-1] > 2:
                    distinct_x.append(x)
            if len(distinct_x) < 4:
                # Blank continuation page (header only)
                if page.extract_words() and any(r['height'] > 20 for r in page.rects):
                    raise ValueError(f"Unrecognised table layout in {pdf_file}")
                continue
            if len(distinct_x) != 16:
                raise ValueError(f"Expected location, service, time and 12 month columns in {pdf_file}, found {len(distinct_x)}")
            x_loc, x_svc, x_time, x_jan = distinct_x[:4]
            month_edges = distinct_x[3:]

            cells = sorted([r for r in page.rects if abs(r['x0'] - x_time) <= 2 and r['height'] > 20], key=lambda r: r['top'])
            texts = [{'loc': [], 'svc': [], 'tm': [], 'dates': defaultdict(list)} for _ in cells]
            for w in page.extract_words():
                mid = (w['top'] + w['bottom']) / 2
                # Words above the first row are the page title/column headings
                if mid < cells[0]['top'] - 0.5 or w['x0'] < x_loc - 2:
                    continue
                inside = [i for i, c in enumerate(cells) if c['top'] - 0.5 <= mid <= c['bottom'] + 0.5]
                if len(inside) != 1:
                    raise ValueError(f"Word {w['text']!r} in {pdf_file} is not inside exactly one table row")
                t = texts[inside[0]]
                if w['x0'] < x_svc - 2:
                    t['loc'].append(w)
                elif w['x0'] < x_time - 2:
                    t['svc'].append(w)
                elif w['x0'] < x_jan - 2:
                    t['tm'].append(w)
                else:
                    month = next((i for i in range(12) if w['x0'] < month_edges[i + 1] - 2), 11)
                    t['dates'][month].append(w)

            def join(words):
                return ' '.join(w['text'] for w in sorted(words, key=lambda w: (round(w['top']), w['x0'])))

            for t in texts:
                rows.append({
                    'loc': join(t['loc']),
                    'svc': join(t['svc']),
                    'tm': join(t['tm']),
                    'dates': {m: join(ws) for m, ws in t['dates'].items()},
                })

    # A row split across a page break leaves a continuation cell holding only the times of its last day
    merged = []
    for row in rows:
        if merged and not row['loc'] and not row['svc'] and re.fullmatch(r'[\d:.\s–-]+', row['tm']):
            merged[-1]['tm'] += ' ' + row['tm']
            continue
        merged.append(row)
    return merged


def listed_dates(row, year):
    """All dates in the month columns of a row, plus any cell values that are not valid days of the month."""
    dates, bad = [], []
    for month, text in row['dates'].items():
        for token in re.findall(r'\d+', text):
            try:
                dates.append(date(year, month + 1, int(token)))
            except ValueError:
                bad.append((month, token))
    return dates, bad


def first_visit(row, day, days, year):
    """Earliest listed date for `day`, correcting known one-day shifts; raises if the dates don't fit the row's days.

    `days` are all the days named in the row (a row can list e.g. Wednesday and Thursday visits).
    A stray date on another weekday (a typo in the source) is ignored only if it is later than the first visit.
    """
    dates, bad = listed_dates(row, year)
    shift = SOURCE_CORRECTIONS.get((row['loc'], day), 0)
    dates = sorted(d + timedelta(days=shift) for d in dates)
    on_day = [d for d in dates if d.strftime('%A') == day]
    if not on_day:
        raise ValueError(f"No listed date for {row['loc']} falls on {day}")
    stray = [d for d in dates if d.strftime('%A') not in days]
    if any(d < on_day[0] for d in stray) or any(month < on_day[0].month - 1 for month, _ in bad):
        raise ValueError(f"Dates listed before the first {day} for {row['loc']}")
    return on_day[0].isoformat()


def parse_pdf(pdf_file):
    """Return one dict per stop visit pattern (stop, van, day, rota week, times, first visit date) in a PDF."""
    with pdfplumber.open(pdf_file) as pdf:
        title = pdf.pages[0].extract_text()
    year_match = re.search(r'Timetables\s*[–-]\s*(20\d\d)', title)
    if not year_match:
        raise ValueError(f"No timetable year in {pdf_file}")
    year = int(year_match.group(1))

    visits = []
    for row in read_pdf_rows(pdf_file):
        entries = ENTRY_RE.findall(row['tm'].replace('–', '-'))
        if not entries or not row['loc']:
            raise ValueError(f"Could not read day/time cell {row['tm']!r} for {row['loc']!r} in {pdf_file}")

        svc = row['svc']
        mobile_name = next((f'Mobile Library {v}' for v in ('South', 'North', 'East') if v in svc), None)
        if not mobile_name:
            raise ValueError(f"Unknown service {svc!r} for {row['loc']!r}")

        loc_parts = [p.strip() for p in row['loc'].replace('–', '-').replace('—', '-').split('-', 1)]
        community = loc_parts[0]
        stop = loc_parts[1] if len(loc_parts) > 1 and loc_parts[1] else community

        days = {DAYS[e[0].lower()] for e in entries}
        for day_abbr, rota, arrival, departure in entries:
            day = DAYS[day_abbr.lower()]
            if not rota:
                raise ValueError(f"No rota week for {row['loc']!r} ({row['tm']!r})")
            visits.append({
                'mobile': mobile_name,
                'community': community,
                'stop': stop,
                'day': day,
                'rota': re.sub(r'\s', '', rota),
                'arrival': normalise_time(arrival),
                'departure': normalise_time(departure),
                'start': first_visit(row, day, days, year),
            })
    return visits


def fetch_pdfs(raw_dir):
    """Archive the timetable page and each linked route PDF into raw_dir; return the PDF directory."""
    page = save_raw(raw_dir, 'mobile-library.html', TIMETABLE_URL)
    names = sorted(set(re.findall(re.escape(PDF_BASE_URL) + r'([A-Z])\.pdf', page)))
    if not names:
        raise ValueError('No timetable PDF links found on the mobile library page')
    for name in names:
        save_raw(raw_dir / 'pdfs', f'{name}.pdf', f'{PDF_BASE_URL}{name}.pdf')
    return raw_dir / 'pdfs'


def run(pdf_dir=None):
    """Extract stop schedules from the Lincolnshire PDFs, geocode stops, and write data/lincolnshire.csv.

    Fetches and archives the source into raw/lincolnshire/<today>/ unless `pdf_dir` is given.
    """
    if pdf_dir is None:
        pdf_dir = fetch_pdfs(RAW_ROOT / datetime.now().strftime('%Y-%m-%d'))
    geocoder = Geocoder()
    stops = []

    for pdf_file in sorted(Path(pdf_dir).glob('*.pdf')):
        for v in parse_pdf(pdf_file):
            community, stop_loc = v['community'], v['stop']
            route_name = f"{v['mobile']} - {v['day']} {v['rota']}"

            geo = geocoder.resolve(LOCAL_AUTHORITY, community, stop_loc)
            address = f"{stop_loc}, {community}, Lincolnshire".strip(', ')

            # Rota weeks like '1&3' or '2&4' are fortnightly, a single week is every four weeks
            frequency = 'FREQ=WEEKLY;INTERVAL=2' if '&' in v['rota'] else 'FREQ=WEEKLY;INTERVAL=4'

            stops.append({
                'Local authority': LOCAL_AUTHORITY,
                'Local authority code': LOCAL_AUTHORITY_CODE,
                'Mobile name': v['mobile'],
                'Route': route_name,
                'Community': community,
                'Stop': stop_loc,
                'Address': address,
                'Postcode': geo.get('postcode', ''),
                'GeoX': geo.get('geox', ''),
                'GeoY': geo.get('geoy', ''),
                'Day': v['day'],
                'Type': 'Public',
                'Arrival': v['arrival'],
                'Departure': v['departure'],
                'Frequency': frequency,
                'Start': v['start'],
                'End': '',
                'Exceptions': '',
                'Timetable': TIMETABLE_URL
            })

    geocoder.save_caches()

    # Disambiguate parallel runs in Lincolnshire:
    # When a synthesized route has overlapping stop time windows, it represents multiple
    # distinct vehicle circuits operating in the sector. Separate them into Route 1, Route 2, etc.
    def to_min(t_str):
        if not t_str or ':' not in t_str:
            return 0
        h, m = t_str.split(':')
        return int(h) * 60 + int(m)

    by_route = defaultdict(list)
    for s in stops:
        by_route[s['Route']].append(s)

    final_stops = []
    for r_name, r_stops in by_route.items():
        r_stops.sort(key=lambda s: to_min(s['Arrival']))
        circuits = []
        for s in r_stops:
            s_arr = to_min(s['Arrival'])
            placed = False
            for c in circuits:
                last_dep = to_min(c[-1]['Departure'])
                if s_arr >= last_dep:
                    c.append(s)
                    placed = True
                    break
            if not placed:
                circuits.append([s])

        if len(circuits) == 1:
            final_stops.extend(r_stops)
        else:
            for idx, c in enumerate(circuits, 1):
                for s in c:
                    s['Route'] = f"{r_name} Route {idx}"
                    final_stops.append(s)

    print(f"Extracted {len(final_stops)} stops across {len(set(s['Route'] for s in final_stops))} routes for Lincolnshire.")
    create_mobile_library_file('lincolnshire.csv', final_stops)


if __name__ == '__main__':
    run()
