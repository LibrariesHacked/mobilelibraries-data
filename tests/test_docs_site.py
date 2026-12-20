import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import generate_briefing, prepare_docs


class PrepareDocsTests(unittest.TestCase):
    def test_committed_briefing_matches_generator(self):
        root = Path(__file__).resolve().parent.parent
        with tempfile.TemporaryDirectory() as temporary:
            generated = Path(temporary) / "briefing.md"
            with patch.object(generate_briefing, "BRIEFING_MD", generated):
                generate_briefing.generate_briefing()
            self.assertEqual(
                (root / "docs/briefing.md").read_text(encoding="utf-8"),
                generated.read_text(encoding="utf-8"),
            )

    def test_prepares_site_with_revision_matched_links(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "source"
            prepare_docs.prepare(destination, "abc123")
            homepage = (destination / "index.md").read_text(encoding="utf-8")
            route_page = (destination / "routing.md").read_text(encoding="utf-8")
            self.assertIn("layout: default", homepage)
            self.assertIn("data.mobilelibraries", (destination / "_config.yml").read_text(encoding="utf-8"))
            self.assertIn("raw.githubusercontent.com/LibrariesHacked/mobilelibraries-data/abc123/data/", homepage)
            self.assertIn("accuracy-audit-checkpoint.html", homepage)
            self.assertIn("mobilelibraries-data/blob/abc123/LICENSE.md", homepage)
            self.assertNotIn("mobilelibraries-data/blob/abc123/LICENSE.html", homepage)
            self.assertIn("github.com/LibrariesHacked/mobilelibraries-data/blob/abc123/scripts/routing.py", route_page)
            self.assertNotIn("{{ raw_base }}", homepage)
            self.assertNotIn("{{ authority_count }}", homepage)
            self.assertTrue((destination / "assets/css/style.scss").exists())

    def test_rejects_nonempty_destination(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary)
            existing = destination / "keep.txt"
            existing.write_text("keep", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "not empty"):
                prepare_docs.prepare(destination, "abc123")
            self.assertEqual("keep", existing.read_text(encoding="utf-8"))

    def test_briefing_uses_snapshot_year_for_history(self):
        root = Path(__file__).resolve().parent.parent
        summary = json.loads((root / "data/summary.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as temporary:
            temporary = Path(temporary)
            source = temporary / "summary.json"
            output = temporary / "briefing.md"
            for year in (2027, 2028):
                with self.subTest(year=year):
                    summary["generated_at"] = f"{year}-01-01T00:00:00+00:00"
                    source.write_text(json.dumps(summary), encoding="utf-8")
                    with (patch.object(generate_briefing, "SUMMARY_JSON", source),
                          patch.object(generate_briefing, "BRIEFING_MD", output)):
                        generate_briefing.generate_briefing()
                    briefing = output.read_text(encoding="utf-8")
                    self.assertIn(f"Service provision over time (2010–{year})", briefing)
                    self.assertIn(f"| {year} | Change (2010–{year}) |", briefing)


if __name__ == "__main__":
    unittest.main()
