import csv
import tempfile
import unittest
from pathlib import Path

from scripts import prepare_docs


class PrepareDocsTests(unittest.TestCase):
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

    def test_council_audit_tracks_every_published_service(self):
        root = Path(__file__).resolve().parent.parent
        with (root / "services.csv").open(encoding="utf-8", newline="") as stream:
            expected = {r["local_authority"] for r in csv.DictReader(stream)
                        if r["status"] == "Active Verified"}
        rows = (root / "docs/council-audit.md").read_text(encoding="utf-8").splitlines()
        tracked = [line.split("|")[1].strip() for line in rows
                   if line.startswith("| ") and not line.startswith("| Council")
                   and not line.startswith("| :")]
        self.assertEqual(len(tracked), len(set(tracked)))
        self.assertEqual(set(tracked), expected)


if __name__ == "__main__":
    unittest.main()
