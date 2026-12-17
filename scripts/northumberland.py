"""
Northumberland County Council Mobile Library Ingestion Script
Harvests live timetables from Northumberland Libraries Spydus portal:
- North Mobile: https://northumberland.spydus.co.uk/cgi-bin/spydus.exe/MSGTRNGEN/WPAC/NORTHMOBILEROUTE
- West Mobile: https://northumberland.spydus.co.uk/cgi-bin/spydus.exe/MSGTRNGEN/WPAC/WESTMOBILEROUTE
Resolves postcodes, validates schema compliance, and updates services.csv, geocache, and historical vehicle registries.
"""

from _common import SCHEMA_COLUMNS, TITLE_CASE_MAP, batch_lookup_postcodes, clean_time_24h, normalise_postcode
import os
import re
import json
import csv
import time
import urllib.request
from datetime import datetime, timedelta
from bs4 import BeautifulSoup
from frictionless import Resource, Schema
from start_dates import WEEKDAYS

AUTHORITY_NAME = "Northumberland"
AUTHORITY_CODE = "E06000057"
SLUG = "northumberland"

ROUTES_CONFIG = [
    {
        "vehicle": "North Mobile Library",
        "url": "https://northumberland.spydus.co.uk/cgi-bin/spydus.exe/MSGTRNGEN/WPAC/NORTHMOBILEROUTE",
        "raw_name": "north_mobile.html"
    },
    {
        "vehicle": "West Mobile Library",
        "url": "https://northumberland.spydus.co.uk/cgi-bin/spydus.exe/MSGTRNGEN/WPAC/WESTMOBILEROUTE",
        "raw_name": "west_mobile.html"
    }
]

HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) LibrariesHacked/MobileLibrariesMonitor'}
# Match standard UK postcode formats
POSTCODE_RE = re.compile(r"([A-Z]{1,2}[0-9][0-9A-Z]?\s*[0-9][A-Z]{2})", re.I)


FREQUENCY = "FREQ=WEEKLY;INTERVAL=3"
CYCLE_DAYS = 21
VISIT_RE = re.compile(r"(\d{1,2})(?:st|nd|rd|th)\s+([A-Za-z]+)\s*(\([^)]*\))?")
DATES_RE = re.compile(r"^\s*\d{4}:")
TITLE_RE = re.compile(r"Week\s+(\d)\s*-\s*(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday)", re.I)
# "Near School" / "Opposite School" are places along the road, not a visit to the school
ROADSIDE_SCHOOL_RE = re.compile(r"\b(near|opposite|by|beside|outside)\s+(the\s+)?(school|nursery)", re.I)


def stop_type_for(stop_name):
    """Private for stops at a school or nursery; public for anywhere else."""
    lower = stop_name.lower()
    if ROADSIDE_SCHOOL_RE.search(lower):
        return "Public"
    return "Private" if any(w in lower for w in ("school", "nursery")) else "Public"


def parse_visit_dates(dates_str):
    """Split '2026: 16th June, ..., 25th December (No run)' into (visit dates, no-run dates)."""
    year = int(dates_str[:4])
    visits, no_run = [], []
    for day, month, note in VISIT_RE.findall(dates_str):
        d = datetime.strptime(f"{day} {month} {year}", "%d %B %Y").date()
        (no_run if "no run" in note.lower() else visits).append(d)
    return visits, no_run


def check_visit_dates(title, visits, no_run):
    """Fail loudly unless the listed dates fall on the route's day, three weeks apart (a no-run date still counts)."""
    all_dates = sorted(visits + no_run)
    if not visits or any(WEEKDAYS[d.weekday()] != title["day"] for d in all_dates):
        raise ValueError(f"Visit dates are not all {title['day']}s: {all_dates}")
    if any((b - a).days != CYCLE_DAYS for a, b in zip(all_dates, all_dates[1:])):
        raise ValueError(f"Visit dates are not 3-weekly for {title['text']}: {all_dates}")


def route_week_one_monday(title, visit):
    """Monday of the Week 1 week of the 3-weekly cycle that `visit` (a date on this route) belongs to."""
    return visit - timedelta(days=visit.weekday() + 7 * (title["week"] - 1))


def parse_routes(html, vehicle):
    """Parse a Spydus route page into [{route, day, week, rows, visits, no_run}] for each timetable."""
    soup = BeautifulSoup(html, "html.parser")
    routes = []
    for t in soup.find_all("table"):
        heading = t.find_previous(["h2", "h3"], string=TITLE_RE)
        m = TITLE_RE.search(heading.get_text(" ", strip=True)) if heading else None
        if not m:
            raise ValueError(f"No 'Week N - Day' heading found above a {vehicle} route table")
        text = heading.get_text(" ", strip=True)
        title = {"text": text, "week": int(m.group(1)), "day": m.group(2).title()}

        # The dates ('2026: 16th June, ...') sit between the heading and the table, sometimes in a <p>, sometimes a <div>
        dates_node = t.find_previous(string=DATES_RE)
        if dates_node is None or dates_node.find_previous(["h2", "h3"], string=TITLE_RE) is not heading:
            raise ValueError(f"No visit dates listed for {vehicle} {text}")
        visits, no_run = parse_visit_dates(" ".join(dates_node.split()))
        check_visit_dates(title, visits, no_run)

        rows = []
        for tr in t.find_all("tr")[1:]:
            tds = tr.find_all(["td", "th"])
            if len(tds) < 4:
                raise ValueError(f"Unexpected row in {text}: {tr.get_text(' ', strip=True)}")
            rows.append([td.get_text(" ", strip=True) for td in tds[:4]])
        routes.append({"route": f"{vehicle} {text}", "day": title["day"], "week": title["week"], "title": title,
                       "rows": rows, "visits": visits, "no_run": no_run})
    if not routes:
        raise ValueError(f"No route tables found for {vehicle}")
    return routes


def assign_starts(routes):
    """Set `start` (earliest listed visit) and `exceptions` (listed 'no run' dates) on each route.

    All routes must follow one 3-weekly cycle in which 'Week N' is N-1 weeks after Week 1.
    """
    anchors = {route_week_one_monday(r["title"], min(r["visits"])) for r in routes}
    anchor = min(anchors)
    if any((a - anchor).days % CYCLE_DAYS for a in anchors):
        raise ValueError(f"Routes do not share one 3-weekly cycle: {sorted(anchors)}")
    for r in routes:
        r["start"] = min(r["visits"]).isoformat()
        r["exceptions"] = ",".join(d.isoformat() for d in sorted(r["no_run"]))
    return routes


def run():
    """Fetch Northumberland Spydus routes, geocode postcodes, write data/northumberland.csv, validate, and update registries."""
    print(f"[{SLUG}] Starting ingestion for {AUTHORITY_NAME} ({AUTHORITY_CODE})...")
    date_stamp = datetime.now().strftime("%Y-%m-%d")
    raw_dir = os.path.join("raw", SLUG, date_stamp)
    os.makedirs(raw_dir, exist_ok=True)

    # Load persistent geocache
    geocache_path = os.path.join("geocache", "stops_reference.json")
    if os.path.exists(geocache_path):
        with open(geocache_path, "r", encoding="utf-8") as f:
            geocache = json.load(f)
    else:
        geocache = {}

    raw_stops = []
    all_routes = []
    vehicles_seen = set()

    for cfg in ROUTES_CONFIG:
        v_name = cfg["vehicle"]
        vehicles_seen.add(v_name)
        v_url = cfg["url"]
        raw_file = os.path.join(raw_dir, cfg["raw_name"])

        print(f"[{SLUG}] Fetching {v_name} schedule from {v_url}...")
        req = urllib.request.Request(v_url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=15) as resp:
            html = resp.read().decode("utf-8", errors="ignore")
        with open(raw_file, "w", encoding="utf-8") as f:
            f.write(html)

        v_routes = parse_routes(html, v_name)
        print(f"[{SLUG}] Found {len(v_routes)} route tables for {v_name}")
        for rt in v_routes:
            rt.update(vehicle=v_name, url=v_url)
        all_routes.extend(v_routes)

    for rt in assign_starts(all_routes):
        for stop_raw, pc_raw, arr_raw, dep_raw in rt["rows"]:
            pc_raw = pc_raw.upper()
            if not stop_raw or "route" in stop_raw.lower():
                continue

            arr = clean_time_24h(arr_raw)
            dep = clean_time_24h(dep_raw)
            if not arr or not dep:
                raise ValueError(f"Unreadable times for {stop_raw} in {rt['route']}: {arr_raw!r} {dep_raw!r}")

            # Clean postcode
            m_pc = POSTCODE_RE.search(pc_raw)
            postcode = normalise_postcode(m_pc.group(1)) if m_pc else ""

            # Split stop and community
            if " - " in stop_raw:
                parts = [p.strip() for p in stop_raw.split(" - ", 1)]
                comm = parts[0]
                stop_name = parts[1]
            elif "," in stop_raw:
                parts = [p.strip() for p in stop_raw.split(",", 1)]
                comm = parts[0]
                stop_name = parts[1]
            else:
                comm = stop_raw
                stop_name = stop_raw

            address = f"{stop_name}, {comm}, Northumberland" if stop_name != comm else f"{comm}, Northumberland"

            raw_stops.append({
                "vehicle": rt["vehicle"],
                "route": rt["route"],
                "community": comm,
                "stop": stop_name,
                "address": address,
                "postcode": postcode,
                "day": rt["day"],
                "arr": arr,
                "dep": dep,
                "type": stop_type_for(stop_name),
                "start": rt["start"],
                "exceptions": rt["exceptions"],
                "url": rt["url"]
            })

    print(f"[{SLUG}] Extracted {len(raw_stops)} stops across North & West mobile fleets.")

    # Geocoding
    pcs_to_lookup = set(s["postcode"] for s in raw_stops if s["postcode"] and s["postcode"] not in geocache)
    if pcs_to_lookup:
        print(f"[{SLUG}] Resolving {len(pcs_to_lookup)} postcodes via postcodes.io...")
        resolved = batch_lookup_postcodes(list(pcs_to_lookup))
        for pc, coords in resolved.items():
            geocache[pc] = coords
            geocache[pc.replace(" ", "")] = coords

        with open(geocache_path, "w", encoding="utf-8") as f:
            json.dump(geocache, f, indent=2)

    # Format schema-compliant dataset
    stops_records = []

    for s in raw_stops:
        pc = s["postcode"]
        coords = geocache.get(pc) or geocache.get(pc.replace(" ", ""))
        lat = round(coords[0], 6) if coords else ""
        lng = round(coords[1], 6) if coords else ""

        stops_records.append({
            "Local authority": AUTHORITY_NAME,
            "Local authority code": AUTHORITY_CODE,
            "Mobile name": s["vehicle"],
            "Route": s["route"],
            "Community": s["community"],
            "Stop": s["stop"],
            "Address": s["address"],
            "Postcode": pc,
            "GeoX": lng,
            "GeoY": lat,
            "Day": s["day"],
            "Type": s["type"],
            "Arrival": s["arr"],
            "Departure": s["dep"],
            "Frequency": FREQUENCY,
            "Start": s["start"],
            "End": "",
            "Exceptions": s["exceptions"],
            "Timetable": s["url"]
        })

    stops_records.sort(key=lambda r: (r["Mobile name"], r["Route"], r["Arrival"], r["Community"], r["Stop"]))

    out_csv = os.path.join("data", f"{SLUG}.csv")
    with open(out_csv, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(SCHEMA_COLUMNS)
        for rec in stops_records:
            writer.writerow([rec[TITLE_CASE_MAP[col]] for col in SCHEMA_COLUMNS])

    print(f"[{SLUG}] Saved {len(stops_records)} stops to {out_csv}")

    # Frictionless validation
    print(f"[{SLUG}] Validating schema compliance...")
    schema = Schema("schemas/mobile-library-stops.json")
    # Disable foreign key checks because reference tables are validated separately
    schema.foreign_keys = []
    resource = Resource(out_csv, schema=schema)
    report = resource.validate()
    print(f"[{SLUG}] Validation result: valid={report.valid}, errors={len(report.flatten(['rowNumber', 'fieldNumber', 'code', 'message']))}")
    if not report.valid:
        for err in report.flatten(['rowNumber', 'fieldNumber', 'code', 'message'])[:10]:
            print(f"  Row {err[0]}, Field {err[1]}: [{err[2]}] {err[3]}")
    else:
        print(f"[{SLUG}] 0 schema errors! Validation successful.")

    # Update historical vehicles
    vehicles_csv = os.path.join("history", "historical_mobile_vehicles.csv")
    if os.path.exists(vehicles_csv) and vehicles_seen:
        existing_rows = []
        with open(vehicles_csv, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            v_fieldnames = reader.fieldnames
            existing_rows = list(reader)

        existing_keys = {(r.get("Local authority"), r.get("Mobile name")) for r in existing_rows}
        added = 0
        for v in sorted(vehicles_seen):
            key = (AUTHORITY_NAME, v)
            if key not in existing_keys:
                existing_rows.append({
                    "Local authority": AUTHORITY_NAME,
                    "Mobile name": v,
                    "Dataset slug": SLUG,
                    "Status": "Active",
                    "Notes": "Northumberland County Council mobile library vehicle (3-weekly rural rota)"
                })
                added += 1

        if added > 0:
            with open(vehicles_csv, "w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=v_fieldnames)
                writer.writeheader()
                writer.writerows(existing_rows)
            print(f"[{SLUG}] Added {added} vehicles to historical vehicle registry.")

    # Update services.csv
    services_csv = "services.csv"
    if os.path.exists(services_csv):
        rows = []
        with open(services_csv, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            s_fieldnames = reader.fieldnames
            rows = list(reader)

        updated = False
        today = datetime.now().strftime("%Y-%m-%d")
        for r in rows:
            if r.get("dataset_slug") == SLUG or r.get("local_authority_code") == AUTHORITY_CODE:
                r["has_mobile_service"] = "Yes"
                r["status"] = "Active Verified"
                r["source_url"] = "https://www.northumberland.gov.uk/libraries-and-archives/mobile-library-services"
                r["source_format"] = "Spydus Library Catalog"
                r["last_checked"] = today
                r["last_updated"] = today
                r["notes"] = f"Harvested {len(stops_records)} stops across North Mobile and West Mobile routes on 3-weekly cycle."
                updated = True
                break

        if updated:
            with open(services_csv, "w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=s_fieldnames)
                writer.writeheader()
                writer.writerows(rows)
            print(f"[{SLUG}] Updated services.csv record for Northumberland.")


if __name__ == "__main__":
    run()
