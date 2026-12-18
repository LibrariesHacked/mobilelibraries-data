"""Prepare existing Markdown for the Cayman GitHub Pages build."""

import argparse
import csv
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import quote, urlsplit

ROOT = Path(__file__).resolve().parent.parent
REPOSITORY = "LibrariesHacked/mobilelibraries-data"
LINK = re.compile(r"\]\(([^)]+)\)")
PAGES = [
    ("Overview", "index.html"),
    ("Briefing", "briefing.html"),
    ("Fields & schedules", "schema.html"),
    ("Locations", "geocoding.html"),
    ("Routes", "routing.html"),
    ("Services", "services-registry.html"),
    ("What needs checking", "accuracy-audit-checkpoint.html"),
    ("Council audit", "council-audit.html"),
    ("How we check the data", "assurance.html"),
    ("Automated checks", "validation.html"),
    ("Usage", "usage.html"),
    ("Contributing", "contributing.html"),
]


def prepare(destination: Path, ref: str) -> None:
    if destination.exists() and any(destination.iterdir()):
        raise ValueError(f"Documentation destination is not empty: {destination}")
    destination.mkdir(parents=True, exist_ok=True)
    ref = quote(ref, safe="")
    summary = json.loads((ROOT / "data/summary.json").read_text(encoding="utf-8"))
    with (ROOT / "data/uk_mobile_library_route_omissions.csv").open(
        encoding="utf-8", newline=""
    ) as file:
        omissions = sum(1 for _ in csv.DictReader(file))
    values = {
        "snapshot_date": summary["generated_at"][:10],
        "scheduled_stops": f"{summary['national_totals']['stops']:,}",
        "authority_count": f"{summary['national_totals']['authorities_with_mobile_service']:,}",
        "route_legs": f"{summary['national_totals']['trips']:,}",
        "route_omissions": f"{omissions:,}",
        "raw_base": f"https://raw.githubusercontent.com/{REPOSITORY}/{ref}",
        "repo_tree": f"https://github.com/{REPOSITORY}/tree/{ref}",
        "repo_blob": f"https://github.com/{REPOSITORY}/blob/{ref}",
    }
    navigation = '<nav class="site-nav" aria-label="Documentation">' + "".join(
        f'<a href="{{{{ \"/{path}\" | relative_url }}}}">{label}</a>'
        for label, path in PAGES
    ) + "</nav>"
    notice = (
        "> **Our checks:** We use council information and automated checks, and "
        "continue to review the data. See [what still needs checking](accuracy-audit-checkpoint.html).\n\n"
    )

    def replace_link(match):
        target = match.group(1)
        path, separator, fragment = target.partition("#")
        if path.startswith("../") or path.startswith("audit-reports/"):
            resolved = (ROOT / "docs" / path).resolve()
            relative = resolved.relative_to(ROOT).as_posix()
            kind = "tree" if resolved.is_dir() or path.endswith("/") else "blob"
            target = f"https://github.com/{REPOSITORY}/{kind}/{ref}/{quote(relative, safe='/')}"
            if separator:
                target += separator + fragment
        elif path.endswith(".md") and not urlsplit(path).scheme and not path.startswith("//"):
            target = path[:-3] + ".html" + (separator + fragment if separator else "")
        return f"]({target})"

    titles = {Path(path).stem: label for label, path in PAGES}
    for source in sorted((ROOT / "docs").glob("*.md")):
        markdown = source.read_text(encoding="utf-8")
        for key, value in values.items():
            markdown = markdown.replace("{{ " + key + " }}", value)
        markdown = LINK.sub(replace_link, markdown)
        title = ("UK mobile libraries data" if source.stem == "index"
                 else titles.get(source.stem, source.stem.replace("-", " ").title()))
        front_matter = f"---\nlayout: default\ntitle: {json.dumps(title)}\n---\n\n"
        (destination / source.name).write_text(
            front_matter + navigation + "\n\n" + (notice if source.stem != "index" else "") + markdown,
            encoding="utf-8",
        )
    shutil.copy(ROOT / "_config.yml", destination / "_config.yml")
    shutil.copytree(ROOT / "docs/assets", destination / "assets")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    git_ref = os.environ.get("SITE_GIT_REF") or subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    prepare(args.destination, git_ref)
