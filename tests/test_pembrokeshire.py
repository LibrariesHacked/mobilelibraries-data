import csv
import unittest
from datetime import date, timedelta
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import pembrokeshire


class PembrokeshireTimetableTests(unittest.TestCase):
    def test_published_moved_day_is_a_separate_one_day_visit(self):
        source = Path('raw/pembrokeshire/2026-11-19/mobile_library.html').read_text(encoding='utf-8')
        stops = pembrokeshire.parse_page(source)
        moved = [row for row in stops if '(moved ' in row[0]]
        self.assertEqual(len(moved), 6)
        self.assertEqual({(r[1], r[6].isoformat(), r[8].isoformat()) for r in moved},
                         {('Monday', '2026-12-21', '2026-12-21')})
        self.assertEqual(len([r for r in stops if r[0].startswith('Route F:') and '(moved ' not in r[0]]), 6)

    def test_rejects_moved_date_with_wrong_weekday(self):
        day, dates = pembrokeshire.parse_dates('Friday 2 October, TUESDAY 21 December', 2026)
        with self.assertRaisesRegex(ValueError, 'weekday'):
            pembrokeshire.visit_cycle(day, dates)

    def test_published_rows_generate_only_the_listed_visits(self):
        source = Path('raw/pembrokeshire/2026-11-19/mobile_library.html').read_text(encoding='utf-8')
        expected = {(r[0], r[2], r[3]): set(r[7]) for r in pembrokeshire.parse_page(source)}
        with Path('data/pembrokeshire.csv').open(encoding='utf-8', newline='') as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), len(expected))
        for row in rows:
            start, end = date.fromisoformat(row['start']), date.fromisoformat(row['end'])
            exceptions = set(filter(None, row['exceptions'].split(',')))
            actual = {start + timedelta(days=offset)
                      for offset in range(0, (end - start).days + 1, 28)
                      if (start + timedelta(days=offset)).isoformat() not in exceptions}
            self.assertEqual(actual, expected[(row['route'], row['community'], row['stop'])])


if __name__ == '__main__':
    unittest.main()
