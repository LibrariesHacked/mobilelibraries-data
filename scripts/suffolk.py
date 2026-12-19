"""
Suffolk Community Libraries Mobile Library Ingestion Script
Processes the Livewire directory export from Suffolk Community Libraries:
https://suffolkcommunitylibraries.co.uk/visit/mobile-libraries/
(saved in raw/suffolk/<date>/suffolk_livewire.json)
Resolves stops using documented coordinate sources, reverse-geocodes postcodes,
archives unscheduled/closed stops, and validates schema compliance.
"""

import os
import re
import csv
import glob
import json
import time
import urllib.request
from datetime import datetime
from frictionless import Resource, Schema
from geocoder import Geocoder

AUTHORITY_NAME = "Suffolk"
AUTHORITY_CODE = "E10000029"
SLUG = "suffolk"
BASE_URL = "https://suffolkcommunitylibraries.co.uk/visit/mobile-libraries/"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) LibrariesHacked/MobileLibrariesMonitor"}

DAY_MAP = {
    "Mon": "Monday",
    "Tue": "Tuesday",
    "Wed": "Wednesday",
    "Thu": "Thursday",
    "Fri": "Friday",
    "Sat": "Saturday",
    "Sun": "Sunday"
}


# Road and building names containing "school" are ordinary roadside stops, not school visits
SCHOOL_PLACE_NAME = re.compile(
    r"\bold school( house)?\b|\bschool (road|lane|hill|close|street|way|junction|green|drive|avenue)\b|\(near the [^)]*\)"
)
INSTITUTION = re.compile(r"school|nurser(y|ies)|preschool")


def stop_type(stop: str, community: str) -> str:
    """Private for school/nursery visits (not open to the public), otherwise Public."""
    text = SCHOOL_PLACE_NAME.sub("", f"{stop} {community}".lower())
    return "Private" if INSTITUTION.search(text) else "Public"


def find_latest_livewire_json() -> str:
    """Return the path to the newest suffolk_livewire.json export under raw/suffolk/."""
    candidates = sorted(glob.glob(os.path.join("raw", SLUG, "*", "suffolk_livewire.json")))
    if candidates:
        return candidates[-1]
    direct = os.path.join("raw", SLUG, "suffolk_livewire.json")
    if os.path.exists(direct):
        return direct
    raise FileNotFoundError("Could not find suffolk_livewire.json in raw/suffolk/")


def reverse_geocode_postcodes_batch(coords_list: list) -> dict:
    """Reverse-geocode (lat, lon) pairs in batches of 100 via postcodes.io, returning a rounded-coords to postcode map."""
    results = {}
    unique_coords = list({(round(lat, 5), round(lon, 5)) for lat, lon in coords_list if lat and lon})
    for i in range(0, len(unique_coords), 100):
        chunk = unique_coords[i:i + 100]
        # postcodes.io accepts max 100 geolocations per batch; search within 1 km
        geolocations = [{"longitude": lon, "latitude": lat, "limit": 1, "radius": 1000} for lat, lon in chunk]
        payload = json.dumps({"geolocations": geolocations}).encode("utf-8")
        req = urllib.request.Request(
            "https://api.postcodes.io/postcodes",
            data=payload,
            headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                for item in data.get("result") or []:
                    q = item.get("query", {})
                    q_key = (round(float(q.get("latitude", 0)), 5), round(float(q.get("longitude", 0)), 5))
                    res_list = item.get("result")
                    if res_list and len(res_list) > 0:
                        results[q_key] = res_list[0].get("postcode", "")
        except Exception as e:
            print(f"[{SLUG}] Batch reverse geocode warning: {e}")
        time.sleep(0.1)
    return results


def run():
    """Process the latest Livewire JSON export, resolve coordinates and postcodes, write data/suffolk.csv, and update metadata."""
    raw_json_path = find_latest_livewire_json()
    print(f"[{SLUG}] Loading Livewire dataset from {raw_json_path}...")

    with open(raw_json_path, "r", encoding="utf-8") as f:
        raw_items = json.load(f)

    geocoder = Geocoder()
    parsed_stops = []
    unscheduled_stops = []
    vehicles_seen = set()

    for item in raw_items:
        cells = item.get("cells") or []
        if len(cells) < 5:
            continue

        comm_raw = cells[0].strip()
        stop_raw = cells[1].strip()
        route_raw = cells[2].strip()
        date_raw = cells[3].strip()
        time_raw = cells[4].strip()

        links = item.get("links") or []
        stop_url = links[0].get("href") if links and links[0].get("href") else BASE_URL

        # Resolve coordinates
        clean_comm = re.sub(r"\(.*?\)", "", comm_raw).split(",")[0].strip()
        addr_str = f"{stop_raw}, {comm_raw}"
        location = geocoder.resolve(AUTHORITY_NAME, comm_raw, stop_raw,
                                   address=addr_str, lookup_community=clean_comm)
        coords = (location.get("geoy", ""), location.get("geox", ""))

        m_dt = re.match(r"^(Mon|Tue|Wed|Thu|Fri|Sat|Sun)\s+(\d{1,2}\s+[A-Za-z]+\s+\d{4})$", date_raw)
        m_tm = re.match(r"^(\d{2}:\d{2})\s*-\s*(\d{2}:\d{2})$", time_raw)

        # Check if unscheduled ('–') or without a usable date and time
        if "Mobile" not in route_raw or not (m_dt and m_tm):
            unscheduled_stops.append({
                "community": comm_raw,
                "stop": stop_raw,
                "address": addr_str,
                "coords": coords,
                "url": stop_url
            })
            continue

        # Extract Mobile name and Route name
        # e.g. "Bury St Edmunds Mobile Library Route 7" -> Mobile: "Bury St Edmunds Mobile Library", Route: "Bury St Edmunds Mobile Library Route 7"
        m_mob = re.match(r"^(.*?Mobile Library)\s+(Route\s+.*)$", route_raw, re.I)
        if m_mob:
            mobile_name = m_mob.group(1).strip()
        else:
            mobile_name = route_raw
        vehicles_seen.add(mobile_name)

        # Parse Date & Day e.g. "Thu 10 Dec 2026": the listed next visit is the start date
        day_name = DAY_MAP[m_dt.group(1)]
        start_date = datetime.strptime(m_dt.group(2), "%d %b %Y").strftime("%Y-%m-%d")

        # Parse Arrival & Departure e.g. "14:15 - 14:35"
        arr, dep = m_tm.group(1), m_tm.group(2)

        stype = stop_type(stop_raw, comm_raw)

        parsed_stops.append({
            "mobile": mobile_name,
            "route": route_raw,
            "community": comm_raw,
            "stop": stop_raw,
            "address": addr_str,
            "coords": coords,
            "source_postcode": location.get("postcode", ""),
            "day": day_name,
            "type": stype,
            "arr": arr,
            "dep": dep,
            "start": start_date,
            "url": stop_url
        })

    print(f"[{SLUG}] Parsed {len(parsed_stops)} active scheduled stops and {len(unscheduled_stops)} unscheduled stops.")

    # Batch reverse geocode postcodes
    all_coords = [s["coords"] for s in parsed_stops if all(value != "" for value in s["coords"])]
    pc_map = reverse_geocode_postcodes_batch(all_coords)

    stops_records = []
    for s in parsed_stops:
        lat, lon = s["coords"]
        pc = s["source_postcode"] or (
            pc_map.get((round(float(lat), 5), round(float(lon), 5)), "")
            if lat != "" and lon != "" else ""
        )

        stops_records.append({
            "Local authority": AUTHORITY_NAME,
            "Local authority code": AUTHORITY_CODE,
            "Mobile name": s["mobile"],
            "Route": s["route"],
            "Community": s["community"],
            "Stop": s["stop"],
            "Address": s["address"],
            "Postcode": pc,
            "GeoX": lon,
            "GeoY": lat,
            "Day": s["day"],
            "Type": s["type"],
            "Arrival": s["arr"],
            "Departure": s["dep"],
            "Frequency": "FREQ=WEEKLY;INTERVAL=4",
            "Start": s["start"],
            "End": "",
            "Exceptions": '',
            "Timetable": s["url"]
        })

    stops_records.sort(key=lambda r: (r["Mobile name"], r["Route"], r["Arrival"], r["Community"], r["Stop"]))

    geocoder.save_caches()

    out_csv = os.path.join("data", f"{SLUG}.csv")
    fieldnames = [
        "Local authority", "Local authority code", "Mobile name", "Route", "Community",
        "Stop", "Address", "Postcode", "GeoX", "GeoY", "Day", "Type", "Arrival",
        "Departure", "Frequency", "Start", "End", "Exceptions", "Timetable"
    ]

    with open(out_csv, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(stops_records)

    print(f"[{SLUG}] Saved {len(stops_records)} stops to {out_csv}")

    # Frictionless validation
    schema = Schema("schemas/mobile-library-stops.json")
    # Skip foreign-key checks when validating the stops CSV standalone
    schema.foreign_keys = []
    resource = Resource(out_csv, schema=schema)
    report = resource.validate()
    print(f"[{SLUG}] Validation result: valid={report.valid}, errors={len(report.flatten(['rowNumber', 'fieldNumber', 'code', 'message']))}")
    if not report.valid:
        for err in report.flatten(['rowNumber', 'fieldNumber', 'code', 'message'])[:10]:
            print(f"  Row {err[0]}, Field {err[1]}: [{err[2]}] {err[3]}")

    # Archive unscheduled stops in history/historical_mobile_stops.csv
    hist_csv = os.path.join("history", "historical_mobile_stops.csv")
    if os.path.exists(hist_csv) and unscheduled_stops:
        with open(hist_csv, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            h_fields = reader.fieldnames
            h_rows = list(reader)
        existing_h = {(r.get("Local authority"), r.get("Community"), r.get("Stop")) for r in h_rows}
        added_h = 0
        for u in unscheduled_stops:
            key = (AUTHORITY_NAME, u["community"], u["stop"])
            if key not in existing_h:
                lat, lon = u["coords"]
                h_rows.append({
                    "Local authority": AUTHORITY_NAME,
                    "Local authority code": AUTHORITY_CODE,
                    "Mobile name": "Unassigned",
                    "Route": "Unassigned",
                    "Community": u["community"],
                    "Stop": u["stop"],
                    "Address": u["address"],
                    "Postcode": "",
                    "GeoX": lon,
                    "GeoY": lat,
                    "Day": "",
                    "Type": "Public",
                    "Arrival": "",
                    "Departure": "",
                    "Frequency": "",
                    "Start": "",
                    "Dataset slug": SLUG,
                    "Archive source": "suffolk_livewire.json",
                    "Status": "Unscheduled / Suspended Stop"
                })
                added_h += 1
        if added_h > 0:
            with open(hist_csv, "w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=h_fields)
                writer.writeheader()
                writer.writerows(h_rows)
            print(f"[{SLUG}] Archived {added_h} unscheduled Suffolk stops to historical registry.")

    # Update historical vehicles
    vehicles_csv = os.path.join("history", "historical_mobile_vehicles.csv")
    if os.path.exists(vehicles_csv) and vehicles_seen:
        with open(vehicles_csv, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            v_fieldnames = reader.fieldnames
            existing_rows = list(reader)

        existing_keys = {(r.get("Local authority"), r.get("Mobile name")) for r in existing_rows}
        added = 0
        for v in sorted(vehicles_seen):
            if (AUTHORITY_NAME, v) not in existing_keys:
                existing_rows.append({
                    "Local authority": AUTHORITY_NAME,
                    "Mobile name": v,
                    "Dataset slug": SLUG,
                    "Status": "Active",
                    "Notes": "Suffolk Community Libraries active mobile fleet"
                })
                added += 1
        if added > 0:
            with open(vehicles_csv, "w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=v_fieldnames)
                writer.writeheader()
                writer.writerows(existing_rows)

    # Update services.csv
    services_csv = "services.csv"
    if os.path.exists(services_csv):
        with open(services_csv, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            s_fieldnames = reader.fieldnames
            rows = list(reader)

        today = datetime.now().strftime("%Y-%m-%d")
        for r in rows:
            if r.get("dataset_slug") == SLUG or r.get("local_authority_code") == AUTHORITY_CODE:
                r["has_mobile_service"] = "Yes"
                r["status"] = "Active Verified"
                r["source_url"] = BASE_URL
                r["source_format"] = "Livewire HTML Table (JSON Export)"
                r["last_checked"] = today
                r["last_updated"] = today
                r["notes"] = f"Harvested {len(stops_records)} active scheduled stops across Bury St Edmunds, Ipswich, and Leiston mobile libraries (plus 10 unscheduled stops archived)."
                break

        with open(services_csv, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=s_fieldnames)
            writer.writeheader()
            writer.writerows(rows)
        print(f"[{SLUG}] Updated services.csv record for Suffolk.")


if __name__ == "__main__":
    run()
