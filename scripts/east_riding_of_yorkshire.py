"""
Ingestion script for East Riding of Yorkshire Mobile Library Service.
Harvests all 150 stops and live timetables directly from East Riding Libraries
DirectoryJS JSON endpoints (https://www.eastridinglibraries.co.uk, directories 2 and 1),
resolves postcodes and coordinates, writes data/east_riding_of_yorkshire.csv,
validates schema compliance, and updates services.csv and geocache.
"""

from _common import batch_lookup_postcodes
import os
import re
import csv
import json
import time
import html
from collections import Counter
from datetime import datetime, timedelta
import urllib.request
from frictionless import Resource, Schema

DATASET_SLUG = "east_riding_of_yorkshire"
AUTHORITY_NAME = "East Riding of Yorkshire"
GSS_CODE = "E06000011"
BASE_URL = "https://www.eastridinglibraries.co.uk"
DIR2_URL = f"{BASE_URL}/index.php?option=com_erycdirectory&task=entrydata.fetchsearchentries&format=json&directory_id=2"
DIR1_URL = f"{BASE_URL}/index.php?option=com_erycdirectory&task=entrydata.fetchsearchentries&format=json&directory_id=1"
SOURCE_PAGE = f"{BASE_URL}/find-a-library/mobiles-and-at-home-service"

# Visits before this date are ignored: the directory lists visits from 2024 to 2028, and this is the
# timetable year the dataset covers.
WINDOW_START = datetime(2026, 1, 1)
# "Week N" route labels count weeks of the 4-week rota from this Monday. The source has no week
# numbers: the labels only group stops visited in the same week of the cycle.
ROTA_START = datetime(2026, 1, 5)

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) LibrariesHacked/MobileLibrariesMonitor"}


def get_json(url: str, retries: int = 3, delay: float = 1.0) -> dict:
    """Fetch and decode JSON from url with up to retries attempts spaced by delay seconds."""
    req = urllib.request.Request(url, headers=HEADERS)
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return json.loads(resp.read().decode("utf-8", errors="replace"))
        except Exception as e:
            if attempt == retries - 1:
                raise e
            time.sleep(delay)
    return {}






def fix_road(text: str) -> str:
    """Undo the source's find-and-replace of 'rd' with 'Road' inside words (e.g. GilbeRoadyke -> Gilberdyke)."""
    return re.sub(r"(?<=[a-z])Road(?=[a-z])", "rd", text)


def hhmm(value: str) -> str:
    """Validate a DirectoryJS 24-hour time such as '14:30'."""
    if not re.fullmatch(r"\d{2}:\d{2}", value or ""):
        raise ValueError(f"Unexpected visit time {value!r}")
    return value


def venue_key(alias: str) -> str:
    """Key shared by a venue (aike_mobile_library) and its schedule (lib_aikemobilelibrary_default_normal)."""
    alias = re.sub(r"^lib_|mobilelibrary_default_normal$", "", alias.lower())
    return re.sub(r"[^a-z0-9]|mobile_?library", "", alias)


def build_schedule(visits: list) -> dict:
    """Derive day, times, frequency, start, end and exceptions from a venue's DirectoryJS visit entries.

    Only visits from WINDOW_START are used. If the visit times changed during that window, the
    dates run from the first visit at the current times. Series dates that the venue has no
    visit for (all of them are listed bank holiday closures) become exceptions.
    """
    dated = []
    for vis in visits:
        visit_date = datetime.strptime(vis["Date"], "%Y-%m-%d")
        slot = (hhmm(vis["Times"][0]["from"]), hhmm(vis["Times"][0]["to"]))
        dated.append((visit_date, slot))
    dated.sort()
    window = [v for v in dated if v[0] >= WINDOW_START] or dated

    # Keep the run of visits at the latest times
    current = window[-1][1]
    first = len(window) - 1
    while first > 0 and window[first - 1][1] == current:
        first -= 1
    target_dates = [v[0] for v in window[first:]]

    gaps = Counter((b - a).days for a, b in zip(target_dates, target_dates[1:]))
    if not gaps:
        raise ValueError(f"Cannot work out the visit frequency from a single visit on {target_dates[0]:%Y-%m-%d}")
    interval_days = gaps.most_common(1)[0][0]
    if interval_days % 7:
        raise ValueError(f"Visit gap of {interval_days} days is not a whole number of weeks")
    weeks = interval_days // 7

    listed = set(target_dates)
    off_rhythm = [d for d in target_dates if (d - target_dates[0]).days % interval_days]
    if off_rhythm:
        raise ValueError(f"Visits off the {weeks}-weekly rhythm: {[d.strftime('%Y-%m-%d') for d in off_rhythm]}")
    exceptions = []
    d = target_dates[0]
    while d <= target_dates[-1]:
        if d not in listed:
            exceptions.append(d.strftime("%Y-%m-%d"))
        d += timedelta(days=interval_days)

    return {
        "start": target_dates[0].strftime("%Y-%m-%d"),
        "end": target_dates[-1].strftime("%Y-%m-%d"),
        "day": target_dates[0].strftime("%A"),
        "arrival": current[0],
        "departure": current[1],
        "frequency": f"FREQ=WEEKLY;INTERVAL={weeks}",
        "exceptions": ",".join(exceptions),
        "week": (target_dates[0] - ROTA_START).days // 7 % 4 + 1,
    }


def parse_schedules(dir1_data: dict) -> dict:
    """Open visit entries per mobile library venue, keyed by venue_key."""
    schedules = {}
    for e in dir1_data.get("searchEntries", []):
        venue = e.get("search_data", {}).get("venue", "")
        if "mobile" in venue.lower():
            exceptions = e.get("search_data", {}).get("exceptions", [])
            # Closed == 0 identifies scheduled open visit dates in DirectoryJS exceptions
            schedules[venue_key(e.get("alias", ""))] = [
                x for x in exceptions if x.get("Closed") == 0 and x.get("Times") and x["Times"][0].get("from")
            ]
    return schedules


def parse_venues(dir2_data: dict) -> list:
    """Mobile library stop venues from Directory 2."""
    venues = []
    for e in dir2_data.get("searchEntries", []):
        alias = e.get("alias", "")
        if "mobile_library" in alias:
            s_data = e.get("search_data", {})
            raw_name = s_data.get("name", [""])[0]
            contact = s_data.get("contact", [{}])[0] if isinstance(s_data.get("contact"), list) and s_data.get("contact") else {}
            venues.append({
                "alias": alias,
                "base": venue_key(alias),
                "name": fix_road(html.unescape(raw_name).strip()),
                "building": fix_road(contact.get("buildingName", "").strip()),
                "addr1": fix_road(contact.get("addressLine1", "").strip()),
                "addr2": fix_road(contact.get("addressLine2", "").strip()),
                "town": fix_road(contact.get("townOrVillage", "").strip()),
                "postcode": contact.get("postcode", "").strip()
            })
    return venues


def build_stop_records(venues: list, schedules: dict, geo_lookup: dict) -> list:
    """One record per venue, with its schedule from the matching Directory 1 entry."""
    stops_records = []
    for v in venues:
        visits = schedules.get(v["base"])
        if not visits:
            raise ValueError(f"No scheduled visits found for {v['name']} ({v['alias']})")
        sched_info = build_schedule(visits)
        day_name = sched_info["day"]

        # Coordinates
        pc = v["postcode"]
        geo_info = geo_lookup.get(pc)
        if geo_info:
            geox = round(geo_info["lng"], 6)
            geoy = round(geo_info["lat"], 6)
            postcode = geo_info["postcode"]
        else:
            geox, geoy = "", ""
            postcode = pc

        # Community, Stop, Address
        community = v["town"] if v["town"] else v["name"].replace("Mobile Library", "").strip()
        stop_name = v["building"] or v["addr1"] or v["name"]
        if stop_name == v["name"] and "Mobile Library" in stop_name:
            stop_name = stop_name.replace("Mobile Library", "").strip()

        addr_parts = [p for p in [v["building"], v["addr1"], v["addr2"], v["town"]] if p]
        # Deduplicate repeated address components while preserving order
        address = ", ".join(dict.fromkeys(addr_parts))

        route_name = f"Week {sched_info['week']} {day_name}"
        timetable_url = f"{BASE_URL}/find-a-library/?entry={v['alias']}"

        stops_records.append({
            "Local authority": AUTHORITY_NAME,
            "Local authority code": GSS_CODE,
            "Mobile name": "East Riding Mobile Library",
            "Route": route_name,
            "Community": community,
            "Stop": stop_name,
            "Address": address,
            "Postcode": postcode,
            "GeoX": geox,
            "GeoY": geoy,
            "Day": day_name,
            "Type": "Public",
            "Arrival": sched_info["arrival"],
            "Departure": sched_info["departure"],
            "Frequency": sched_info["frequency"],
            "Start": sched_info["start"],
            "End": sched_info["end"],
            "Exceptions": sched_info["exceptions"],
            "Timetable": timetable_url
        })
    return stops_records


def main():
    """Harvest East Riding DirectoryJS venues and schedules, geocode postcodes, and write data/east_riding_of_yorkshire.csv."""
    date_stamp = datetime.now().strftime("%Y-%m-%d")
    raw_dir = os.path.join("raw", DATASET_SLUG, date_stamp)
    os.makedirs(raw_dir, exist_ok=True)

    print(f"[{DATASET_SLUG}] Fetching Directory 2 (Venues)...")
    dir2_data = get_json(DIR2_URL)
    with open(os.path.join(raw_dir, "directory_2_venues.json"), "w", encoding="utf-8") as f:
        json.dump(dir2_data, f, indent=2)

    print(f"[{DATASET_SLUG}] Fetching Directory 1 (Schedules)...")
    dir1_data = get_json(DIR1_URL)
    with open(os.path.join(raw_dir, "directory_1_schedules.json"), "w", encoding="utf-8") as f:
        json.dump(dir1_data, f, indent=2)

    schedules = parse_schedules(dir1_data)
    venues = parse_venues(dir2_data)
    postcodes_to_lookup = [v["postcode"] for v in venues if v["postcode"]]

    print(f"[{DATASET_SLUG}] Found {len(venues)} mobile library venues.")
    print(f"[{DATASET_SLUG}] Resolving {len(postcodes_to_lookup)} postcodes via postcodes.io batch...")
    geo_lookup = batch_lookup_postcodes(postcodes_to_lookup)

    stops_records = build_stop_records(venues, schedules, geo_lookup)

    print(f"[{DATASET_SLUG}] Extracted {len(stops_records)} stop records.")

    # Write output CSV
    output_path = os.path.join("data", f"{DATASET_SLUG}.csv")
    fieldnames = [
        "Local authority", "Local authority code", "Mobile name", "Route", "Community",
        "Stop", "Address", "Postcode", "GeoX", "GeoY", "Day", "Type", "Arrival",
        "Departure", "Frequency", "Start", "End", "Exceptions", "Timetable"
    ]

    with open(output_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(stops_records)

    print(f"[{DATASET_SLUG}] Saved dataset to {output_path}")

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

    # Update geocache
    geocache_path = os.path.join("geocache", "stops_reference.json")
    if os.path.exists(geocache_path):
        with open(geocache_path, "r", encoding="utf-8") as f:
            geocache = json.load(f)
    else:
        geocache = {}

    added_geos = 0
    for s in stops_records:
        if s["GeoX"] and s["GeoY"]:
            key = f"{AUTHORITY_NAME}|{s['Community']}|{s['Stop']}|{s['Postcode']}".lower()
            if key not in geocache:
                geocache[key] = {
                    "latitude": float(s["GeoY"]),
                    "longitude": float(s["GeoX"]),
                    "postcode": s["Postcode"],
                    "easting": None,
                    "northing": None,
                    "updated": date_stamp
                }
                added_geos += 1

    with open(geocache_path, "w", encoding="utf-8") as f:
        json.dump(geocache, f, indent=2)
    print(f"[{DATASET_SLUG}] Updated reference geocache with {added_geos} new lookups (total {len(geocache)}).")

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
                    row["source_url"] = SOURCE_PAGE
                    row["source_format"] = "JSON API / DirectoryJS"
                    row["last_checked"] = date_stamp
                    row["last_updated"] = date_stamp
                    row["notes"] = f"Harvested {len(stops_records)} stops from official DirectoryJS endpoints on {date_stamp}."
                rows.append(row)
        with open(services_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fn)
            writer.writeheader()
            writer.writerows(rows)
        print(f"[{DATASET_SLUG}] Updated {services_path}")


if __name__ == "__main__":
    main()
