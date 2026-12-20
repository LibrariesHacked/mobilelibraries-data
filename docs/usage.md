# How to run the scripts

## Setup

```bash
git clone https://github.com/librarieshacked/mobilelibraries-data.git
cd mobilelibraries-data
pip install -r requirements.txt
```

Rebuilding road routes requires [local OSRM](routing.md#using-local-osrm).

## 1. Refresh one council

Council scripts read available timetables, find locations from documented
sources and write `data/<council>.csv`. Some need updated source files or
information from the council before they can run. Check the
[data limitations](accuracy-audit-checkpoint.md) before using the results.

```bash
python scripts/conwy.py
python scripts/peterborough.py
python scripts/highland.py
```

Leicestershire uses archived council timetable PDFs. Check for newer
timetables and update the source files and script when needed.

Norfolk reads the council's route PDFs and uses stop-matched map coordinates.
If the council website prevents an automated download, use a reviewed
archive instead. Replace `<date>` with the dated folder to use:

```bash
python scripts/norfolk.py --archive 'raw/norfolk/<date>'
```

Review its dated `source_differences.csv`: it lists map-only and timetable-only
stop identities. The PDF supplies the published stops and visit dates; the map
supplies coordinates where the stop matches. The map's feature count and IDs are
checked, but these checks do not prove that the council sources are complete.

North Lincolnshire archives the current map, popup calendar and service page.
It retains each active map feature and uses only the popup's dated visits;
the council's explicit closure notice takes precedence over conflicting popup
dates. Review the dated `source_issues.csv` for inconsistent dates and map
points. Identically named features with different points are distinguished
by their listed arrival times; they are not verified unique-stop counts.
If the council's service page blocks automated access, use the reviewed
archive instead, replacing `<date>` with the dated folder:

```bash
python scripts/north_lincolnshire.py --archive 'raw/north_lincolnshire/<date>'
```

For assumptions in the Highland and Eilean Siar data, see
[data limitations](accuracy-audit-checkpoint.md). Eilean Siar's script uses
the archived calendars and refuses to refresh once they have expired; update
the source files and script when newer calendars are available.

## 2. Rebuild routes and check the data

After refreshing a council, reapply reviewed overrides, rebuild its routes,
then combine and validate the national data:

```bash
python scripts/manual_geocode.py --apply-overrides
python scripts/routing.py --authority <council_slug> --engine osrm --osrm-url http://127.0.0.1:5099/route/v1/driving
python scripts/combine.py
python scripts/validate.py
```

Repeat the route command for each changed council. See
[routing](routing.md#commands) for other options and
[validation](validation.md) for what the checks cover.

## 3. Fix stop locations

See [fixing stop locations](geocoding.md#fixing-stop-locations) for the review
queue and requirements for a sourced override.

## 4. Build the documentation site

The site uses the GitHub Pages Cayman theme and is configured for
`https://data.mobilelibraries.org/`. To build it locally:

```bash
bundle install
python scripts/prepare_docs.py site-source
bundle exec jekyll serve --source site-source --destination _site
```

`site-source` must be empty or absent; it and `_site` are generated and ignored
by Git. The preparation step ties downloads and repository links to the current
commit. The Pages workflow builds on pull requests, deploys on pushes to `main`,
and supports manual deployment. Enable GitHub Pages with **GitHub Actions** as
the source, configure the custom domain in repository Pages settings, and point
the `data` DNS CNAME to `librarieshacked.github.io` after the domain is added
to GitHub. Verify the domain with GitHub first where possible, and enable HTTPS
when the certificate is available.
