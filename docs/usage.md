# How to run the scripts

## 1. Refresh one council

Where source material is available, council scripts read the timetable, resolve
documented coordinates and write `data/<council>.csv`. Some require manual
source updates or are blocked pending council information; see the
[audit checkpoint](accuracy-audit-checkpoint.md) before running them:

```bash
python scripts/conwy.py
python scripts/peterborough.py
python scripts/highland.py
```

Leicestershire uses the three archived council 2027 timetable PDFs, including
both route columns and the dates explicitly listed for each route. Review and
update the sources when the council publishes newer timetables.

Norfolk reads the council's route PDFs and uses stop-matched map coordinates.
To use the reviewed December 2026 archive if the council website prevents an
automated download:

```bash
python scripts/norfolk.py --archive raw/norfolk/2026-12-19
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

## 2. Rebuild routes and check the data

After refreshing the council, reapply any reviewed overrides, rebuild its
routes, then combine and validate the national data. The commands and local
OSRM setup are in [data checking and quality](validation.md).

The combine step builds:

* `data/uk_mobile_library_stops.csv` / `.geojson` (combined scheduled stops)
* `data/uk_mobile_library_stops_accuracy.csv` (5-tier location accuracy)
* `data/uk_mobile_library_routes.csv` / `.geojson` (combined road routes)
* `data/uk_mobile_library_route_omissions.csv` (route groups omitted and why)
* `data/library-services.csv` (council lookup copied from `services.csv`)
* `data/summary.json` (national and per-council stats, coverage, and accuracy)

## 3. Other road route commands

```bash
python scripts/routing.py --authority shropshire
python scripts/routing.py --all
python scripts/routing.py --authority somerset --force
```

See [driving routes between stops](routing.md).

## 4. Fix stop locations

```bash
python scripts/manual_geocode.py --export-queue
python scripts/manual_geocode.py --import-queue data/geocoding_review_queue.csv
python scripts/manual_geocode.py --apply-overrides
```

Overrides require a named reviewer, source reference and verification notes. Reapply them after
refreshing a council, then rebuild its routes and the national files. See
[location and map coordinates](geocoding.md).

## 5. Build the documentation site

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
