# How to run the scripts

## 1. Refresh one council

Each active council has a script in `scripts/<council>.py` that downloads its timetable, saves raw files to `raw/<council>/<YYYY-MM-DD>/`, standardises times and repeat rules, looks up coordinates (5 dp), and writes `data/<council>.csv`:

```bash
python scripts/conwy.py
python scripts/peterborough.py
python scripts/highland.py
```

For Somerset, `python scripts/somerset.py --refresh-archived-schedule` rolls
dates forward using the archived PDF without changing coordinates. It does not
check the live timetable; check the council source separately. Refresh the
routes and national files afterwards.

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

Overrides require a named reviewer and verification notes. Reapply them after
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
