import re
import csv
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import angus
import fife
import the_scottish_borders as borders


class PublishedTimetableTests(unittest.TestCase):
    def test_angus_uses_source_week_and_excludes_cancelled_dates(self):
        stops = angus.parse_angus_pdf('raw/angus/2026-11-18/Mobile-Library-Timetable-Aut-2026-Spring-2027-.pdf')
        wellbank = next(s for s in stops if s['mobile'] == 'Van 1 - Isla'
                        and s['community'] == 'Wellbank' and s['stop'] == 'Gagiebank')
        self.assertEqual(('Van 1 - Isla - Week 2 - Monday', '2026-10-05', '2027-03-22', '2026-12-28'),
                         (wellbank['route'], wellbank['start'], wellbank['end'], wellbank['exceptions']))
        inverarity = next(s for s in stops if s['community'] == 'Inverarity' and s['day'] == 'Monday')
        self.assertEqual(('Week 1', '2027-01-04'), (inverarity['week'], inverarity['exceptions']))

    def test_angus_rejects_missing_or_inconsistent_dates(self):
        with self.assertRaisesRegex(ValueError, 'fortnightly'):
            angus.listed_schedule([['Monday dates Oct 5 | Nov 2', None]], 2026, 'Monday')
        with self.assertRaisesRegex(ValueError, 'Invalid or missing'):
            angus.listed_schedule([['Monday dates Oct 5', None]], 2026, 'Tuesday')

    def test_angus_refresh_preserves_locations_and_rejects_mismatched_names(self):
        source = {'mobile': 'Bus', 'day': 'Monday', 'arrival': '09:00', 'departure': '09:30',
                  'start': '2026-10-05', 'end': '2027-03-22', 'exceptions': '2026-12-28',
                  'route': 'Week 2', 'community': 'Example', 'stop': 'Hall'}
        row = {'mobile_name': 'Bus', 'day': 'Monday', 'arrival': '09:00', 'departure': '09:30',
               'start': '2026-10-05', 'route': 'Week 1', 'community': 'Example', 'stop': 'Hall',
               'geox': '-2.00000', 'geoy': '56.00000'}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'angus.csv'
            with path.open('w', encoding='utf-8', newline='') as file:
                writer = csv.DictWriter(file, fieldnames=row)
                writer.writeheader()
                writer.writerow(row)
            with (patch.object(angus, 'DATA_FILE', path),
                  patch.object(angus, 'parse_angus_pdf', return_value=[source]),
                  patch.object(angus, 'create_mobile_library_file') as write):
                angus.refresh_archived_schedule()
                updated = write.call_args.args[1][0]
                self.assertEqual(('Week 2', '2026-12-28', '-2.00000', '56.00000'),
                                 (updated['route'], updated['exceptions'], updated['geox'], updated['geoy']))
                source['stop'] = 'Different'
                with self.assertRaisesRegex(ValueError, 'stop differs'):
                    angus.refresh_archived_schedule()
                self.assertEqual(1, write.call_count)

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
