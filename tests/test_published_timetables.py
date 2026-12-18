import re
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import fife
import the_scottish_borders as borders


class PublishedTimetableTests(unittest.TestCase):
    def test_fife_2027_friday_route_two_uses_its_own_dates_despite_pdf_spacing(self):
        source = fife.PDF_SOURCES[1]
        stops = fife.parse_pdf_timetable(
            'raw/fife/2026-12-18/east.pdf', source['vehicle'], source['url'])
        route = [s for s in stops if s['route'].endswith('Friday Route 2')]
        self.assertTrue(route)
        self.assertEqual({(s['start'], s['end'], s['exceptions']) for s in route},
                         {('2027-01-15', '2027-03-26', '')})

    def test_borders_source_dates_match_all_expanded_routes(self):
        for van, url, filename in borders.PDF_SOURCES:
            path = Path('raw/the_scottish_borders/2026-12-18') / filename
            stops = borders.parse_timetable(path.read_bytes(), van, url)
            routes = {s['week_day']: s for s in stops}
            with borders.pdfplumber.open(path) as pdf:
                for page in pdf.pages:
                    for table in page.extract_tables():
                        heading = next((str(row[0]).strip() for row in table
                                        if row[0] and re.search(r'\bweek\s+\d+\b', str(row[0]), re.I)), None)
                        if heading not in routes:
                            continue
                        listed = []
                        for row in table:
                            if len(row) >= 3 and row[1] and row[2]:
                                continue
                            for match in borders.VISIT_DATE_RE.finditer(str(row[0] or '')):
                                month = borders.MONTHS.get(match.group(2).lower())
                                if month:
                                    listed.append(date(2027, month, int(match.group(1))))
                        route = routes[heading]
                        start, end = date.fromisoformat(route['start']), date.fromisoformat(route['end'])
                        exceptions = set(route['exceptions'].split(','))
                        expanded = [start + timedelta(days=n)
                                    for n in range(0, (end - start).days + 1, 14)
                                    if (start + timedelta(days=n)).isoformat() not in exceptions]
                        self.assertEqual(expanded, listed, (van, heading))


if __name__ == '__main__':
    unittest.main()
