from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import cornwall


class CornwallTimetableTests(unittest.TestCase):
    def test_archived_page_has_expected_dated_timetables(self):
        page = Path("raw/cornwall/2026-12-17/mobile-library.html").read_text(encoding="utf-8")
        cornwall.validate_timetable_links(page)

    def test_changed_timetable_link_or_date_range_is_rejected(self):
        page = Path("raw/cornwall/2026-12-17/mobile-library.html").read_text(encoding="utf-8")

        with self.assertRaisesRegex(ValueError, "timetable links changed"):
            cornwall.validate_timetable_links(page.replace("wk1-july26-jan-27.docx", "new-week1.docx"))

        with self.assertRaisesRegex(ValueError, "timetable date range changed"):
            cornwall.validate_timetable_links(page.replace("Week 1 timetable (July 2026 - Jan 2027)",
                                                        "Week 1 timetable (July 2027 - Jan 2028)"))
