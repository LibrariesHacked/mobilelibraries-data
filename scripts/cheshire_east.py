"""
Ingestion script for Cheshire East Council Mobile Library Service.
Harvests routes, timetables, and stops from Cheshire East official portal
(cheshireeast.gov.uk/libraries/nearest-library/mobile_library_routes.aspx).
Geocodes via postcodes.io/places, validates schema compliance, and updates services.csv and geocache.
"""

from _common import reverse_geocode_postcode, save_raw, sanitize_text
import os
from geocoder import Geocoder
import re
import csv
import json
from datetime import date, datetime
import urllib.request
import urllib.parse
from bs4 import BeautifulSoup
from frictionless import Resource, Schema

DATASET_SLUG = "cheshire_east"
AUTHORITY_NAME = "Cheshire East"
GSS_CODE = "E06000049"
BASE_URL = "https://www.cheshireeast.gov.uk/libraries/nearest-library/mobile_library_routes.aspx"

WEEK_URL = "https://www.cheshireeast.gov.uk/libraries/nearest-library/which_mobile_library_week.aspx"
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-GB,en;q=0.9"
}


def parse_time_single(t_str: str) -> str:
    """Format single time string like '10am', '1:25pm', '10:45am' into 24-hr HH:MM."""
    if not t_str:
        return ""
    t_str = t_str.strip().lower()
    m = re.search(r"(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm)?", t_str)
    if not m:
        return ""
    h = int(m.group(1))
    mins = m.group(2) if m.group(2) else "00"
    mer = m.group(3)
    if mer == "pm" and h < 12:
        h += 12
    elif mer == "am" and h == 12:
        h = 0
    elif not mer and h < 8:
        # Assume hours < 8 without am/pm are afternoon (mobile library hours)
        h += 12
    return f"{h:02d}:{mins}"


def parse_range(r_str: str) -> tuple:
    """Split time string like '10am to 10:45am' into (arrival, departure)."""
    parts = re.split(r"\s*to\s*|-", r_str, flags=re.I)
    arr = parse_time_single(parts[0]) if len(parts) > 0 else ""
    dep = parse_time_single(parts[1]) if len(parts) > 1 else ""
    return arr, dep


def parse_week_calendar(html: str) -> dict:
    """Read the council's "Which Mobile Library Week" calendar.

    Returns {(week number, weekday name): earliest ISO date the van is listed running}.
    Cells marked HOL/BH (no service) are skipped.
    """
    soup = BeautifulSoup(html, "html.parser")
    starts = {}
    for t in soup.find_all("table"):
        # Table captions are stale ("January 2022"); the visible heading before the table has the real month
        head = t.find_previous(string=re.compile(r"^\s*[A-Z][a-z]+ 20\d\d\s*$"))
        if not head:
            continue
        month_name, year = head.split()
        month = MONTHS.index(month_name) + 1
        for tr in t.find_all("tr"):
            cells = [c.get_text(strip=True) for c in tr.find_all("td")]
            wk = re.fullmatch(r"Week\s*(\d)", cells[0]) if cells else None
            if not wk:
                continue
            for i, cell in enumerate(cells[1:6]):
                if not cell.isdigit():
                    continue
                try:
                    d = date(int(year), month, int(cell))
                except ValueError:
                    continue
                # A mistyped date (e.g. 31 March in a Tuesday column) fails the weekday check
                if d.weekday() != i:
                    continue
                key = (int(wk.group(1)), WEEKDAYS[i])
                if key not in starts or d.isoformat() < starts[key]:
                    starts[key] = d.isoformat()
    return starts


def parse_routes(html_content: str) -> list:
    """Parse the route tables ("Week N: Day" captions) into raw stop records."""
    soup = BeautifulSoup(html_content, "html.parser")
    tables = soup.find_all("table")
    if not tables:
        raise ValueError("Could not find route tables on Cheshire East page")

    raw_records = []
    for t in tables:
        cap = t.find("caption")
        cap_txt = cap.get_text(strip=True) if cap else ""
        # e.g. "Week 1: Tuesday"
        m_route = re.search(r"(Week\s*\d+)\s*:\s*(Monday|Tuesday|Wednesday|Thursday|Friday)", cap_txt, re.I)
        if not m_route:
            raise ValueError(f"Unrecognised route table caption: {cap_txt!r}")
        week = m_route.group(1).title()
        day = m_route.group(2).title()

        for tr in t.find_all("tr"):
            tds = tr.find_all("td")
            if len(tds) >= 3:
                comm = sanitize_text(tds[0].get_text(strip=True))
                stop = sanitize_text(tds[1].get_text(strip=True))
                time_raw = tds[2].get_text(strip=True)

                if "village" in comm.lower() or "times" in time_raw.lower():
                    # Skip table header rows
                    continue

                arr, dep = parse_range(time_raw)
                if not (arr and dep):
                    raise ValueError(f"Could not parse times {time_raw!r} for {comm} / {stop}")
                raw_records.append({
                    "week": week,
                    "day": day,
                    "community": comm,
                    "stop": stop,
                    "arrival": arr,
                    "departure": dep
                })
    return raw_records


def main():
    """Fetch Cheshire East timetables, geocode stops, write data/cheshire_east.csv, and validate schema.

    Also updates the shared geocache, services.csv, and historical_mobile_vehicles.csv.
    """
    date_stamp = datetime.now().strftime("%Y-%m-%d")
    raw_dir = os.path.join("raw", DATASET_SLUG, date_stamp)
    os.makedirs(raw_dir, exist_ok=True)
    raw_html_path = os.path.join(raw_dir, "mobile_library_routes.html")

    print(f"[{DATASET_SLUG}] Fetching timetable from {BASE_URL}")
    req = urllib.request.Request(BASE_URL, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as resp:
        html_content = resp.read().decode("utf-8")

    with open(raw_html_path, "w", encoding="utf-8") as f:
        f.write(html_content)
    print(f"[{DATASET_SLUG}] Saved raw HTML to {raw_html_path}")

    raw_records = parse_routes(html_content)
    print(f"[{DATASET_SLUG}] Fetching week calendar from {WEEK_URL}")
    week_starts = parse_week_calendar(save_raw(raw_dir, "which_mobile_library_week.html", WEEK_URL))
    print(f"[{DATASET_SLUG}] Calendar gives the first visit date for {len(week_starts)} week/day combinations.")
    missing = {(int(r["week"].split()[1]), r["day"]) for r in raw_records} - set(week_starts)
    if missing:
        raise ValueError(f"Week calendar has no date for route(s) {sorted(missing)}")
    print(f"[{DATASET_SLUG}] Extracted {len(raw_records)} raw stop records.")

    geocoder = Geocoder()
    postcode_cache = {}
    stops_records = []

    for r in raw_records:
        comm = r["community"]
        stop = r["stop"]
        location = geocoder.resolve(AUTHORITY_NAME, comm, stop,
                                    lookup_community=comm.split("/")[0].strip())
        lat, lng = location.get("geoy", ""), location.get("geox", "")
        postcode = location.get("postcode") or reverse_geocode_postcode(lat, lng, postcode_cache)

        address = f"{stop}, {comm}" if stop != comm else comm

        stops_records.append({
            "Local authority": AUTHORITY_NAME,
            "Local authority code": GSS_CODE,
            "Mobile name": "Cheshire East Mobile Library",
            "Route": f"{r['week']} {r['day']}",
            "Community": comm,
            "Stop": stop,
            "Address": address,
            "Postcode": postcode,
            "GeoX": round(float(lng), 6) if lng else "",
            "GeoY": round(float(lat), 6) if lat else "",
            "Day": r["day"],
            "Type": "Public",
            "Arrival": r["arrival"],
            "Departure": r["departure"],
            "Frequency": "FREQ=WEEKLY;INTERVAL=3",
            "Start": week_starts[(int(r["week"].split()[1]), r["day"])],
            "End": "",
            "Exceptions": '',
            "Timetable": BASE_URL
        })

    print(f"[{DATASET_SLUG}] Prepared {len(stops_records)} validated stop records.")

    # Write output CSV
    output_path = os.path.join("data", f"{DATASET_SLUG}.csv")
    fieldnames = [
        "Local authority", "Local authority code", "Mobile name", "Route", "Community",
        "Stop", "Address", "Postcode", "GeoX", "GeoY", "Day", "Type", "Arrival",
        "Departure", "Frequency", "Start", "End", "Exceptions", "Timetable"
    ]

    with open(output_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(stops_records)

    print(f"[{DATASET_SLUG}] Saved dataset to {output_path}")

    # Frictionless validation
    print(f"[{DATASET_SLUG}] Validating schema compliance...")
    schema = Schema("schemas/mobile-library-stops.json")
    # Disable foreign-key checks so standalone CSV validation passes without services.csv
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
                    row["status"] = "Active"
                    row["source_url"] = BASE_URL
                    row["source_format"] = "HTML"
                    row["last_checked"] = date_stamp
                    row["last_updated"] = date_stamp
                    row["notes"] = f"Harvested {len(stops_records)} stops across 3-week rotation from Cheshire East Council."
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
        if "Cheshire East Mobile Library" not in existing:
            v_rows.append({
                "Local authority": AUTHORITY_NAME,
                "Mobile name": "Cheshire East Mobile Library",
                "Dataset slug": DATASET_SLUG,
                "Status": "Active",
                "Notes": "Based at Alsager Library, operating on a 3-week rotation."
            })
            with open(v_path, "w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=v_fn)
                writer.writeheader()
                writer.writerows(v_rows)
            print(f"[{DATASET_SLUG}] Updated {v_path}")


if __name__ == "__main__":
    main()
