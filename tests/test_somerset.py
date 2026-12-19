import csv
import sys
import tempfile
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

    def test_december_refresh_selects_the_published_next_cycle(self):
        path = Path('raw/somerset/2026-11-19/mobile_library_routes_2026_2027.pdf')
        stops = somerset.parse_somerset_pdf(path, date(2026, 12, 19))
        self.assertTrue(stops)
        self.assertTrue(all(date.fromisoformat(stop['start']).year == 2027 for stop in stops))

    def test_missing_route_page_fails_before_writing(self):
        path = Path('raw/somerset/2026-11-19/mobile_library_routes_2026_2027.pdf')
        with somerset.pdfplumber.open(path) as pdf:
            incomplete = Mock()
            incomplete.__enter__ = Mock(return_value=Mock(pages=pdf.pages[:-1]))
            incomplete.__exit__ = Mock(return_value=False)
            with patch.object(somerset.pdfplumber, 'open', return_value=incomplete):
                with self.assertRaisesRegex(ValueError, 'Somerset routes differ'):
                    somerset.parse_somerset_pdf(path, date(2026, 12, 19))

    def test_refresh_records_the_actual_check_date(self):
        fields = ['dataset_slug', 'local_authority_code', 'has_mobile_service', 'status',
                  'source_url', 'source_format', 'last_checked', 'last_updated', 'notes']
        with tempfile.TemporaryDirectory() as temp:
            services = Path(temp) / 'services.csv'
            with services.open('w', newline='', encoding='utf-8') as stream:
                writer = csv.DictWriter(stream, fieldnames=fields)
                writer.writeheader()
                writer.writerow({'dataset_slug': 'somerset', 'local_authority_code': somerset.AUTHORITY_CODE})
            with (patch.object(somerset, 'Path', return_value=services),
                  patch.object(somerset, 'download_raw_pdf'),
                  patch.object(somerset, 'parse_somerset_pdf', return_value=[]),
                  patch.object(somerset, 'Geocoder'),
                  patch.object(somerset, 'create_mobile_library_file')):
                somerset.run()
            with services.open(newline='', encoding='utf-8') as stream:
                row = next(csv.DictReader(stream))
            self.assertEqual(row['last_checked'], date.today().isoformat())
            self.assertEqual(row['last_updated'], date.today().isoformat())

    @patch.object(somerset.requests, 'get')
    def test_changed_source_link_is_not_silently_accepted(self, get):
        response = Mock()
        response.content = b'<a href="https://example.org/new.pdf">Mobile library routes</a>'
        get.return_value = response
        with self.assertRaisesRegex(ValueError, 'timetable link changed'):
            somerset.download_raw_pdf()
        self.assertEqual(get.call_count, 1)

    def test_download_uses_pdf_url_after_checking_council_link(self):
        page = Mock(content=f'<a href="{somerset.PDF_URL.split("?")[0]}?e=preview">'
                            'Mobile library routes</a>'.encode())
        pdf = Mock(content=b'approved timetable')
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'mobile_library_routes_2026_2027.pdf').write_bytes(pdf.content)
            with (patch.object(somerset, 'RAW_DIR', root),
                  patch.object(somerset.requests, 'get', side_effect=[page, pdf]) as get):
                somerset.download_raw_pdf()
            self.assertEqual(get.call_args_list[1].args[0], somerset.PDF_URL)

if __name__ == '__main__':
    unittest.main()
