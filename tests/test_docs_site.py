import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from jinja2 import UndefinedError

from scripts import generate_briefing


class DocsSiteTests(unittest.TestCase):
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

    def test_briefing_uses_template_and_rejects_unknown_fields(self):
        with tempfile.TemporaryDirectory() as temporary:
            temporary = Path(temporary)
            template = temporary / "briefing.md.j2"
            output = temporary / "briefing.md"
            source = temporary / "summary.json"
            summary = json.loads(generate_briefing.SUMMARY_JSON.read_text(encoding="utf-8"))
            summary["generated_at"] = "2030-01-01T00:00:00+00:00"
            summary["service_coverage"]["by_status"] = {"Active Verified": 1}
            source.write_text(json.dumps(summary), encoding="utf-8")
            template.write_text("Snapshot: {{ snapshot_label }}; services: {{ active_total }}\n",
                                encoding="utf-8")
            with (patch.object(generate_briefing, "BRIEFING_TEMPLATE", template),
                  patch.object(generate_briefing, "SUMMARY_JSON", source),
                  patch.object(generate_briefing, "BRIEFING_MD", output)):
                generate_briefing.generate_briefing()
                rendered = output.read_text(encoding="utf-8")
                self.assertEqual("Snapshot: January 2030; services: 1\n", rendered)

                template.write_text("{{ unknown_field }}\n", encoding="utf-8")
                with self.assertRaises(UndefinedError):
                    generate_briefing.generate_briefing()
                self.assertEqual(rendered, output.read_text(encoding="utf-8"))

    def test_pages_are_ready_for_direct_jekyll_build(self):
        docs = Path(__file__).resolve().parent.parent / "docs"
        self.assertIn("theme: jekyll-theme-cayman", (docs / "_config.yml").read_text(encoding="utf-8"))
        self.assertEqual("data.mobilelibraries.org", (docs / "CNAME").read_text(encoding="utf-8").strip())
        page_layout = (docs / "_layouts/page.html").read_text(encoding="utf-8")
        self.assertIn("pre > code.language-mermaid", page_layout)
        self.assertIn("mermaid.run", page_layout)
        homepage = (docs / "index.md").read_text(encoding="utf-8")
        self.assertIn("site.github.build_revision", homepage)
        self.assertNotIn("{{ raw_base }}", homepage)
        for page in docs.glob("*.md"):
            with self.subTest(page=page.name):
                content = page.read_text(encoding="utf-8")
                self.assertTrue(content.startswith("---\nlayout: page\n---\n"))
                self.assertNotIn("](../", content)

    def test_briefing_emphasizes_sources_and_accuracy_over_history(self):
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
                    self.assertIn(f"January {year} snapshot", briefing)
                    self.assertIn("## Where the data comes from", briefing)
                    self.assertIn("Postcodes.io place lookup", briefing)
                    self.assertIn("## Location accuracy", briefing)
                    self.assertNotIn("Service provision over time", briefing)
                    self.assertNotIn("By English region", briefing)

    def test_suspended_service_is_separate_from_active_and_closed(self):
        root = Path(__file__).resolve().parent.parent
        summary = json.loads((root / "data/summary.json").read_text(encoding="utf-8"))
        summary["service_coverage"]["total_active_library_authorities"] = 2
        summary["service_coverage"]["by_status"] = {
            "Active (No Public Timetable)": 1,
            "Temporarily Suspended": 1,
        }
        fields = ["local_authority", "local_authority_code", "nation", "status",
                  "has_mobile_service", "notes", "service_discontinued_date"]
        rows = [
            dict(zip(fields, ["Active council", "A", "Scotland", "Active (No Public Timetable)",
                              "Yes", "", ""])),
            dict(zip(fields, ["Suspended council", "B", "Scotland", "Temporarily Suspended",
                              "No", "", ""])),
        ]
        with tempfile.TemporaryDirectory() as temporary:
            temporary = Path(temporary)
            source = temporary / "summary.json"
            services = temporary / "services.csv"
            output = temporary / "briefing.md"
            source.write_text(json.dumps(summary), encoding="utf-8")
            with services.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=fields)
                writer.writeheader()
                writer.writerows(rows)
            with (patch.object(generate_briefing, "SUMMARY_JSON", source),
                  patch.object(generate_briefing, "SERVICES_CSV", services),
                  patch.object(generate_briefing, "BRIEFING_MD", output)):
                generate_briefing.generate_briefing()
            briefing = output.read_text(encoding="utf-8")
            self.assertIn("**Active services:** **1** of **2**", briefing)
            self.assertIn("**1** temporarily suspended; **0** discontinued", briefing)
            self.assertIn("| Scotland | 2 | 0 | 1 | 1 | 0 | 0 |", briefing)
            self.assertIn("**Active services without stop datasets:** Active council.", briefing)
            self.assertIn("**Temporarily suspended services:** Suspended council.", briefing)
            self.assertNotIn("**Incomplete coverage:**", briefing)


if __name__ == "__main__":
    unittest.main()
