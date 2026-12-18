import csv
import sys
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import neath_port_talbot as npt


class NeathPortTalbotTimetableTests(unittest.TestCase):
    def test_published_rows_do_not_extend_past_listed_visits(self):
        root = Path('raw/neath_port_talbot/2026-11-19')
        with patch.object(npt, 'datetime', wraps=datetime) as clock:
            clock.now.return_value = datetime(2026, 12, 18)
            weeks = {week: ('https://example.org', npt.parse_week(
                (root / f'week_{week}.html').read_text(encoding='utf-8'))) for week in (1, 2, 3)}
        built = npt.build_rows(weeks, lambda community, venue: (None, None, ''))
        self.assertEqual(next(row['End'] for row in built if row['Route'] == 'Week 2 Monday'), '2026-11-30')
        expected = {(f'Week {week} {day}', community, venue): set(dates)
                    for week, (_, stops) in weeks.items()
                    for day, community, venue, _, _, dates in stops}
        with Path('data/neath_port_talbot.csv').open(encoding='utf-8', newline='') as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), len(expected))
        for row in rows:
            start, end = date.fromisoformat(row['start']), date.fromisoformat(row['end'])
            actual = {start + timedelta(days=offset) for offset in range(0, (end - start).days + 1, 21)}
            self.assertEqual(actual, expected[(row['route'], row['community'], row['stop'])])


if __name__ == '__main__':
    unittest.main()
