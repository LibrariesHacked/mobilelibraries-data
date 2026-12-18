import sys
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import somerset


class SomersetTimetableTests(unittest.TestCase):
    def test_selects_current_then_next_cycle_with_exceptions(self):
        dates = [date(2026, 10, 2), date(2026, 11, 27),
                 date(2027, 1, 8), date(2027, 2, 5)]
        self.assertEqual(somerset.visit_cycle(dates, date(2026, 11, 27)),
                         (dates[0], dates[1], [date(2026, 10, 30)]))
        self.assertEqual(somerset.visit_cycle(dates, date(2026, 11, 28)),
                         (dates[2], dates[3], []))
        with self.assertRaisesRegex(ValueError, 'No Somerset visit dates remain'):
            somerset.visit_cycle(dates, date(2027, 2, 6))

    def test_archived_pdf_expands_to_exactly_the_selected_published_dates(self):
        path = Path('raw/somerset/2026-11-19/mobile_library_routes_2026_2027.pdf')
        with somerset.pdfplumber.open(path) as pdf:
            for page in pdf.pages[2:]:
                header = ' '.join((page.extract_text() or '').splitlines()[:3])
                day = next(d for d in somerset.WEEKDAYS if d.lower() in header.lower())
                dates = somerset.parse_visit_dates(page, day)
                for as_of in (date(2026, 12, 18), date(2026, 12, 19)):
                    start, end, exceptions = somerset.visit_cycle(dates, as_of)
                    expanded = [start + timedelta(days=n)
                                for n in range(0, (end - start).days + 1, 28)
                                if start + timedelta(days=n) not in exceptions]
                    self.assertEqual(expanded, [d for d in dates if start <= d <= end])

    @patch.object(somerset.requests, 'get')
    def test_changed_source_link_is_not_silently_accepted(self, get):
        response = Mock()
        response.content = b'<a href="https://example.org/new.pdf">Mobile library routes</a>'
        get.return_value = response
        with self.assertRaisesRegex(ValueError, 'timetable link changed'):
            somerset.download_raw_pdf()
        self.assertEqual(get.call_count, 1)

    @patch.object(somerset, 'create_mobile_library_file')
    def test_schedule_refresh_rolls_the_last_route_without_changing_locations(self, write):
        somerset.refresh_archived_schedule(date(2026, 12, 19))
        filename, rows = write.call_args.args
        route = [row for row in rows if row['route'] == 'Route D - Friday']
        self.assertEqual(filename, 'somerset.csv')
        self.assertTrue(route)
        self.assertEqual({row['start'] for row in route}, {'2027-01-29'})
        self.assertTrue(all(row['geox'] and row['geoy'] for row in route))


if __name__ == '__main__':
    unittest.main()
