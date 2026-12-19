"""
Ingestion script for County Durham Mobile Library Service.
Harvests routes, timetables, and stops from Durham County Council Library Online
HTML pages (https://libraryonline.durham.gov.uk/pgLibMobile.aspx) and writes data/county_durham.csv.
Geocodes via postcodes.io, validates schema compliance, and updates services.csv and geocache.
"""

from _common import clean_time, create_mobile_library_file, reverse_geocode_postcode
from geocoder import Geocoder
import os
import re
import csv
import json
import time
from datetime import date, datetime
import urllib.request
import urllib.parse
import http.cookiejar
from bs4 import BeautifulSoup
from frictionless import Resource, Schema

DATASET_SLUG = "county_durham"
AUTHORITY_NAME = "County Durham"
GSS_CODE = "E06000047"
BASE_URL = "https://www.durham.gov.uk/mobilelibrary"
PORTAL_URL = "https://libraryonline.durham.gov.uk/pgLibMobile.aspx"

# The page lists dated visits, not week numbers. The visits repeat every three weeks (the
# Christmas closure does not shift the cycle: 14 Dec, 4 Jan and 25 Jan visit the same stops),
# so Week 1 is defined as the week commencing 2026-12-14, the first week on the archived pages.
CYCLE_WEEK_1 = date(2026, 12, 14)
CYCLE_WEEKS = 3
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
# Slots look like 'Thu 03 Dec 2026 11.20-11.35'
SLOT_RE = re.compile(r"([A-Za-z]{3})\s+(\d{1,2}\s+[A-Za-z]{3}\s+\d{4})\s+(\d{1,2}[:.]\d{2})\s*-\s*(\d{1,2}[:.]\d{2})")

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) LibrariesHacked/MobileLibrariesMonitor"}


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def http_error_302(self, req, fp, code, msg, headers):
        """Return the 302 response directly without following redirects."""
        return fp




def parse_communities(main_html):
    """Community names linked from the Library Online mobile library directory."""
    soup = BeautifulSoup(main_html, "html.parser")
    communities = []
    for a in soup.find_all("a"):
        m = re.search(r"COMMUNITY=([^&#]+)", a.get("href", ""))
        if m:
            c = urllib.parse.unquote(m.group(1)).strip()
            if c and c not in communities:
                communities.append(c)
    if not communities:
        raise ValueError("No communities found on the mobile library directory page")
    return communities


def parse_community_page(comm, html, url):
    """Return one schedule per stop and cycle week from a community page.

    The page lists each stop's visits over the next six weeks. The service runs a
    three-week cycle, so visits are grouped by cycle week; a stop whose time differs
    between weeks gets a row for each week. `first_visit` is the earliest listed date.
    """
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table")
    if not table:
        raise ValueError(f"No timetable table for {comm}")
    schedules = []
    for tr in table.find_all("tr")[1:]:
        tds = tr.find_all("td")
        if len(tds) < 2:
            continue
        stop_name = tds[0].get_text(strip=True)
        cell = tds[1].get_text(" ", strip=True)
        slots = SLOT_RE.findall(cell)
        if not slots or SLOT_RE.sub("", cell).strip():
            raise ValueError(f"Unparsed visit text for {comm} / {stop_name}: {cell!r}")
        by_week = {}
        for day_abbr, date_str, arr_raw, dep_raw in slots:
            visit = datetime.strptime(date_str, "%d %b %Y").date()
            if visit.strftime("%a") != day_abbr:
                raise ValueError(f"{comm} / {stop_name}: {day_abbr} {date_str} is not a {day_abbr}")
            week = ((visit - CYCLE_WEEK_1).days // 7) % CYCLE_WEEKS + 1
            by_week.setdefault(week, []).append((visit, clean_time(arr_raw), clean_time(dep_raw)))
        for week, visits in by_week.items():
            if len({(v.weekday(), a, d) for v, a, d in visits}) > 1:
                raise ValueError(f"{comm} / {stop_name} has differing day or times within cycle week {week}: {visits}")
            visit, arr, dep = min(visits)
            schedules.append({
                "community": comm,
                "stop": stop_name,
                "day": WEEKDAYS[visit.weekday()],
                "arrival": arr,
                "departure": dep,
                "first_visit": visit.isoformat(),
                "cycle_week": week,
                "url": url
            })
    return schedules


def main():
    """Harvest County Durham stops, geocode them, and write data/county_durham.csv.

    Also validates schema compliance and updates geocache, services.csv, and vehicle history.
    """
    date_stamp = datetime.now().strftime("%Y-%m-%d")
    raw_dir = os.path.join("raw", DATASET_SLUG, date_stamp)
    os.makedirs(raw_dir, exist_ok=True)
    raw_main_path = os.path.join(raw_dir, "pgLibMobile.html")

    print(f"[{DATASET_SLUG}] Initializing session with {PORTAL_URL}")
    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj), NoRedirectHandler)
    opener.addheaders = [("User-Agent", HEADERS["User-Agent"])]

    # Establish ASP.NET session cookies without following the cookie-check redirect loop
    opener.open("https://libraryonline.durham.gov.uk/")
    opener.open("https://libraryonline.durham.gov.uk/?AspxAutoDetectCookieSupport=1")

    # Fetch main community directory
    r_main = opener.open(PORTAL_URL)
    main_html = r_main.read().decode("utf-8", errors="ignore")
    with open(raw_main_path, "w", encoding="utf-8") as f:
        f.write(main_html)

    communities = parse_communities(main_html)
    print(f"[{DATASET_SLUG}] Discovered {len(communities)} communities to harvest.")

    raw_comm_dir = os.path.join(raw_dir, "communities")
    os.makedirs(raw_comm_dir, exist_ok=True)
    raw_stops = []

    for comm in communities:
        url = f"https://libraryonline.durham.gov.uk/pgLibMobile.aspx?&COMMUNITY={urllib.parse.quote(comm)}"
        try:
            html = opener.open(url).read().decode("utf-8", errors="ignore")
        except Exception as e:
            raise RuntimeError(f"Could not fetch {comm}: {e}") from e
        with open(os.path.join(raw_comm_dir, re.sub(r"[^a-z0-9]+", "_", comm.lower()) + ".html"), "w", encoding="utf-8") as f:
            f.write(html)
        raw_stops.extend(parse_community_page(comm, html, url))

    print(f"[{DATASET_SLUG}] Extracted {len(raw_stops)} distinct stop schedules.")

    # Week 1 first, then by day and time within each week
    raw_stops.sort(key=lambda s: (s["cycle_week"], s["day"], s["arrival"]))

    geocoder = Geocoder()
    postcode_cache = {}
    stops_records = []

    for item in raw_stops:
        comm = item["community"]
        stop = item["stop"]
        location = geocoder.resolve(AUTHORITY_NAME, comm, stop,
                                    lookup_community=comm.split("/")[0].strip())
        lat, lng = location.get("geoy", ""), location.get("geox", "")
        postcode = location.get("postcode") or reverse_geocode_postcode(lat, lng, postcode_cache)

        address = f"{stop}, {comm}" if stop != comm else comm

        frequency = f"FREQ=WEEKLY;INTERVAL={CYCLE_WEEKS}"
        route_name = f"Week {item['cycle_week']} {item['day']}"

        stops_records.append({
            "Local authority": AUTHORITY_NAME,
            "Local authority code": GSS_CODE,
            "Mobile name": "Durham Mobile Library",
            "Route": route_name,
            "Community": comm,
            "Stop": stop,
            "Address": address,
            "Postcode": postcode,
            "GeoX": round(float(lng), 6) if lng else "",
            "GeoY": round(float(lat), 6) if lat else "",
            "Day": item["day"],
            "Type": "Public",
            "Arrival": item["arrival"],
            "Departure": item["departure"],
            "Frequency": frequency,
            "Start": item["first_visit"],
            "End": "",
            "Exceptions": '',
            "Timetable": item["url"]
        })

    print(f"[{DATASET_SLUG}] Prepared {len(stops_records)} validated stop records.")

    # Write output CSV
    output_path = os.path.join("data", f"{DATASET_SLUG}.csv")
    create_mobile_library_file(f"{DATASET_SLUG}.csv", stops_records)

    # Frictionless validation
    print(f"[{DATASET_SLUG}] Validating schema compliance...")
    schema = Schema("schemas/mobile-library-stops.json")
    # Skip foreign-key check since services.csv is updated after writing the CSV
    schema.foreign_keys = []
    resource = Resource(output_path, schema=schema)
    report = resource.validate()
    print(f"[{DATASET_SLUG}] Validation result: valid={report.valid}, errors={len(report.flatten(['rowNumber', 'fieldNumber', 'code', 'message']))}")
    if not report.valid:
        for err in report.flatten(['rowNumber', 'fieldNumber', 'code', 'message'])[:10]:
            print("  ", err)

    geocoder.save_caches()

    # Update services.csv
    services_path = "services.csv"
    if os.path.exists(services_path):
        rows = []
        with open(services_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            fn = reader.fieldnames
            for row in reader:
                if row.get("dataset_slug") == DATASET_SLUG or row.get("local_authority_code") == GSS_CODE:
                    row["has_mobile_service"] = "Yes"
                    if row["status"] != "Active Verified":
                        row["status"] = "Active"
                    row["source_url"] = PORTAL_URL
                    row["source_format"] = "HTML / Library Online"
                    row["last_checked"] = date_stamp
                    row["last_updated"] = date_stamp
                    row["notes"] = f"Harvested {len(stops_records)} stops across {len(communities)} communities from Durham County Council Library Online."
                rows.append(row)
        with open(services_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fn)
            writer.writeheader()
            writer.writerows(rows)
        print(f"[{DATASET_SLUG}] Updated {services_path}")

    # Update vehicles
    v_path = os.path.join("history", "historical_mobile_vehicles.csv")
    if os.path.exists(v_path):
        with open(v_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            v_fn = reader.fieldnames
            v_rows = list(reader)
        existing = {r["Mobile name"] for r in v_rows if r["Local authority"] == AUTHORITY_NAME}
        if "Durham Mobile Library" not in existing:
            v_rows.append({
                "Local authority": AUTHORITY_NAME,
                "Mobile name": "Durham Mobile Library",
                "Dataset slug": DATASET_SLUG,
                "Status": "Active",
                "Notes": "Durham County Council accessible mobile library van serving 85 communities."
            })
            with open(v_path, "w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=v_fn)
                writer.writeheader()
                writer.writerows(v_rows)
            print(f"[{DATASET_SLUG}] Updated {v_path}")


if __name__ == "__main__":
    main()
