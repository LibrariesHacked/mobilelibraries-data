---
layout: page
---

# Data processing and documentation

## Setup

The [README](https://github.com/LibrariesHacked/mobilelibraries-data#installing) describes installation. Rebuilding road routes uses
[local OSRM](routing.md#using-local-osrm).

## 1. Refresh one council

Council scripts read available timetables, find locations from documented sources and write `data/<council>.csv`. Some need updated source files or information from the council before they can run. The [service registry](services-registry.md) records known gaps and assumptions. For example:

```bash
python scripts/conwy.py
python scripts/peterborough.py
python scripts/highland.py
```

The Highland script looks for documented coordinate sources, including approximate community locations. A stop label containing a named community may be located to that community rather than the specific stop. Where a location cannot be matched, a nearby sourced stop on the same published route can provide an approximate point. Its estimated radius reflects the timetable gap and is not a guaranteed boundary. Some visits remain unlocated where the published information does not identify a defensible area. The script flags implausible route locations before publishing a refresh.

Leicestershire uses archived council timetable PDFs. Newer timetables may require updates to the source files and script.

Norfolk reads the council's route PDFs and uses stop-matched map coordinates. A reviewed archive can be used if the council website prevents an automated download. In this example, `<date>` identifies the dated folder:

```bash
python scripts/norfolk.py --archive 'raw/norfolk/<date>'
```

Its dated `source_differences.csv` lists map-only and timetable-only stop identities for review. The PDF supplies the published stops and visit dates; the map supplies coordinates where the stop matches. The map's feature count and IDs are checked, but these checks do not prove that the council sources are complete.

North Lincolnshire archives the current map, popup calendar and service page. It retains each active map feature and uses only the popup's dated visits. The council's explicit closure notice takes precedence over conflicting popup dates. The dated `source_issues.csv` records inconsistent dates and map points. Identically named features with different points are distinguished by their listed arrival times; they are not verified unique-stop counts. If the council's service page blocks automated access, a reviewed archive can be used. In this example, `<date>` identifies the dated folder:

```bash
python scripts/north_lincolnshire.py --archive 'raw/north_lincolnshire/<date>'
```

Eilean Siar's script uses archived calendars and refuses to refresh once they have expired. Newer calendars require updates to the source files and script.

## 2. Rebuild routes and check the data

After a council refresh, the workflow reapplies reviewed overrides, rebuilds its routes, then combines and validates the national data:

```bash
python scripts/manual_geocode.py --apply-overrides
python scripts/routing.py --authority <council_slug> --engine osrm --osrm-url http://127.0.0.1:5099/route/v1/driving
python scripts/combine.py
python scripts/validate.py
```

The route command applies to each changed council. [Routing](routing.md#commands) describes other options, and [validation](validation.md) describes the checks.

[Fixing stop locations](geocoding.md#fixing-stop-locations) describes location corrections.

## Update the briefing

The briefing is generated from the data and the [briefing template](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/templates/briefing.md.j2). The template controls the wording and layout. It uses Jinja: expressions in double braces are replaced with values prepared by [`scripts/generate_briefing.py`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/scripts/generate_briefing.py).

The script also calculates the figures and table rows. An unknown template value stops generation rather than producing an incomplete briefing.

The following commands regenerate and check the briefing after changes to the template or calculations:

```bash
python scripts/generate_briefing.py
PYTHONPATH=scripts python -m unittest discover -s tests -p 'test_docs_site.py'
```

The generated `docs/briefing.md` is committed alongside the changes. Combining the national data also regenerates it.

## 3. Build the documentation site

The site uses the GitHub Pages Cayman theme and is published from `docs` on `main`. A local build uses:

```bash
bundle install
bundle exec jekyll serve --source docs --destination _site
```

`_site` is generated and ignored by Git. GitHub Pages builds the site when `main` changes. Download links on the published site use the revision used to build it; repository links elsewhere in the guides point to `main`.
