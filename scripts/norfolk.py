"""
Norfolk County Council Mobile Library Ingestion Script
Harvests all mobile library stops from Norfolk County Council's official ArcGIS MapServer (REST JSON):
https://maps.norfolk.gov.uk/arcgis/rest/services/layers_ext/where_i_live/MapServer/16/
Writes data/norfolk.csv, validates schema compliance, and updates services.csv, geocache, and historical vehicle registries.
"""

from _common import reverse_geocode_postcode, sanitize_text, SCHEMA_COLUMNS, TITLE_CASE_MAP
import glob
import os
import re
import ssl
import time
import json
import csv
import urllib.request
from datetime import date, datetime, timedelta
from bs4 import BeautifulSoup
from frictionless import Resource, Schema
from start_dates import first_visit_date

AUTHORITY_NAME = "Norfolk"
AUTHORITY_CODE = "E10000020"
SLUG = "norfolk"

NOTICE_URL = "https://www.norfolk.gov.uk/mobilelibraries"
NOTICE_FILE = "mobile_libraries_notice.txt"
CYCLE_DAYS = 28
REFERENCE_DATE = "2026-01-05"  # start is the first date in a route's 4-weekly cycle on or after this
# The council's 2019 route lookups ("Route Number CEN302 will next visit ... on 25/09/2019"), archived in raw/
LEGACY_FILES = [os.path.join("raw", "norfolk1.json"), os.path.join("raw", "norfolk2.json")]
LEGACY_VISIT_RE = re.compile(r"Route Number ([A-Z]{3}\d{3}) will next visit .* on (\d{2}/\d{2}/\d{4})")

# Internal staff notes left in the council's layer: (community as titled, stop as titled) -> community
SOURCE_CORRECTIONS = {
    ("Mundford Poss Merge", "Impson Way"): "Mundford",  # "poss merge" is a note, not part of the place name
}

ARCGIS_LAYER_URL = "https://maps.norfolk.gov.uk/arcgis/rest/services/layers_ext/where_i_live/MapServer/16/query"
HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) LibrariesHacked/MobileLibrariesMonitor'}

DAY_MAP = {
    '1': 'Monday',
    '2': 'Tuesday',
    '3': 'Wednesday',
    '4': 'Thursday',
    '5': 'Friday'
}

# Matches standard UK postcodes (including GIR 0AA) to detect malformed source values
POSTCODE_RE = re.compile(r"^([A-Za-z][A-Ha-hJ-Yj-y]?[0-9][A-Za-z0-9]? ?[0-9][A-Za-z]{2}|[Gg][Ii][Rr] ?0[Aa]{2})$")


def legacy_route_dates(paths=LEGACY_FILES):
    """
    Dated visits from the council's 2019 route lookups, as {'CEN 302': date(2019, 9, 25)}. Every stop on a route
    gives the same date, and the 4-weekly cycle has kept its phase since (checked against the 2026 notice).
    """
    routes = {}
    for path in paths:
        with open(path, "r", encoding="utf-8") as f:
            features = json.load(f)["features"]
        for feat in features:
            m = LEGACY_VISIT_RE.search(feat["attributes"].get("DETAILS") or "")
            if not m:
                raise ValueError(f"Cannot read a visit date from {feat['attributes'].get('DETAILS')!r}")
            code = m.group(1)
            routes.setdefault(f"{code[:3]} {code[3:]}", set()).add(datetime.strptime(m.group(2), "%d/%m/%Y").date())
    return routes


def cycle_start(anchor, reference=REFERENCE_DATE):
    """First date on or after reference that is a whole number of 4-week cycles from the dated visit anchor."""
    ref = date.fromisoformat(reference)
    return anchor + timedelta(days=-(-(ref - anchor).days // CYCLE_DAYS) * CYCLE_DAYS)


def tidy_name(value):
    """Title-case a place or stop name from the layer (which is upper case) and tidy its punctuation and spacing."""
    name = sanitize_text(value).title()
    name = re.sub(r"(?<=[A-Za-z])'S\b", "'s", name)  # str.title() gives "St Mary'S"
    return re.sub(r"\s*-$", "", name)  # trailing "-" left on a stop name


def load_notice(raw_dir):
    """
    Text of the Christmas cancellation notice on the council's mobile libraries page. The page sits behind a
    Cloudflare challenge, so if it can't be fetched the most recent archived copy is used. Returns (text, date).
    """
    path = os.path.join(raw_dir, NOTICE_FILE)
    if not os.path.exists(path):
        try:
            req = urllib.request.Request(NOTICE_URL, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=30) as resp:
                html = resp.read().decode("utf-8")
            text = BeautifulSoup(html, "html.parser").get_text("\n")
            if "cancellations" not in text:
                raise ValueError("notice not found on page")
            with open(path, "w", encoding="utf-8") as f:
                f.write(f"Source: {NOTICE_URL}\n{text}")
        except Exception as e:
            print(f"[{SLUG}] Could not fetch {NOTICE_URL} ({e}); using the latest archived notice")
    archived = sorted(glob.glob(os.path.join("raw", SLUG, "*", NOTICE_FILE)))
    if not archived:
        return "", None
    latest = archived[-1]
    with open(latest, "r", encoding="utf-8") as f:
        return f.read(), date.fromisoformat(os.path.basename(os.path.dirname(latest)))


NOTICE_LINE_RE = re.compile(r"(Monday|Tuesday|Wednesday|Thursday|Friday)\s+(\d{1,2})\s+([A-Za-z]+)\s*[-–]\s*(.+)")
NOTICE_ROUTE_RE = re.compile(r"\b(CEN|DER|EDE)\s*(\d{3})\b")


def cancelled_route_dates(text, notice_date):
    """
    Parse 'Thursday 24 December - CEN 412, CEN 421, ...' lines into {'CEN 412': date(2026, 12, 24), ...}.
    A route can only be cancelled on a day it was due to run, so each date fixes that route's place in its
    four-weekly cycle. The notice gives no year; it is the first one from the notice date that fits the weekday.
    """
    routes = {}
    for m in NOTICE_LINE_RE.finditer(text):
        weekday, day, month, names = m.groups()
        listed = NOTICE_ROUTE_RE.findall(names)
        if not listed:
            continue
        for year in (notice_date.year, notice_date.year + 1):
            try:
                d = datetime.strptime(f"{day} {month} {year}", "%d %B %Y").date()
            except ValueError:
                raise ValueError(f"Cannot read the date in the notice line {m.group(0)!r}")
            if d.strftime("%A") == weekday and d >= notice_date - timedelta(days=31):
                break
        else:
            raise ValueError(f"No year fits the weekday in the notice line {m.group(0)!r}")
        for centre, number in listed:
            routes[f"{centre} {number}"] = d
    return routes


VEHICLE_MAP = {
    'CEN': 'Central Mobile Library',
    'DER': 'Dereham Mobile Library',
    'EDE': 'East Dereham Mobile Library'
}


def run():
    """Page through Norfolk's ArcGIS MapServer layer, write data/norfolk.csv, validate schema, and update registries."""
    print(f"[{SLUG}] Starting harvest for {AUTHORITY_NAME} ({AUTHORITY_CODE})...")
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

    # Query all records from ArcGIS
    all_features = []
    offset = 0
    batch_size = 1000

    while True:
        # outSR=4326 requests WGS84 lon/lat; paginate in 1000-record batches per ArcGIS limit
        query_url = f"{ARCGIS_LAYER_URL}?where=1%3D1&outFields=*&outSR=4326&resultOffset={offset}&resultRecordCount={batch_size}&f=json"
        print(f"[{SLUG}] Querying ArcGIS features from offset {offset}...")
        raw_file = os.path.join(raw_dir, f"arcgis_layer16_offset_{offset}.json")

        if os.path.exists(raw_file):
            with open(raw_file, "r", encoding="utf-8") as f:
                data = json.load(f)
        else:
            req = urllib.request.Request(query_url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw_bytes = resp.read()
                data = json.loads(raw_bytes.decode("utf-8"))
            with open(raw_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)

        features = data.get("features", [])
        if not features:
            break

        all_features.extend(features)
        print(f"[{SLUG}] Retrieved {len(features)} features (total: {len(all_features)})")

        if not data.get("exceededTransferLimit", False) or len(features) < batch_size:
            break

        offset += batch_size
        time.sleep(0.5)

    print(f"[{SLUG}] Total raw features downloaded: {len(all_features)}")

    notice_text, notice_date = load_notice(raw_dir)
    anchors = cancelled_route_dates(notice_text, notice_date) if notice_text else {}
    print(f"[{SLUG}] Christmas notice gives a dated cycle position for {len(anchors)} routes")
    legacy = legacy_route_dates()
    anchored = set()
    legacy_used = set()
    postcode_cache = {}

    stops_records = []
    vehicles_seen = set()

    for feat in all_features:
        att = feat.get("attributes", {})
        geom = feat.get("geometry", {})

        lng = round(float(geom["x"]), 6) if geom.get("x") not in (None, "NaN") else None
        lat = round(float(geom["y"]), 6) if geom.get("y") not in (None, "NaN") else None

        village = tidy_name(att.get("Village") or "")
        stop_name = tidy_name(att.get("StopName") or "")
        village = SOURCE_CORRECTIONS.get((village, stop_name), village)
        postcode = (att.get("Postcode") or "").strip().upper()
        if postcode and not POSTCODE_RE.match(postcode):
            rev_pc = reverse_geocode_postcode(lat, lng, postcode_cache)
            postcode = rev_pc if rev_pc else ""
        route_num = str(att.get("RouteNumber") or "").strip()
        stop_num = att.get("StopNumber")
        op_centre = (att.get("OperatingCentre") or "").strip().upper()
        arr = (att.get("Arrival") or "").strip()
        dep = (att.get("Departure") or "").strip()

        # Day derived from first digit of route number
        day_digit = route_num[0] if route_num else ""
        if day_digit not in DAY_MAP:
            raise ValueError(f"Route number {route_num!r} does not start with a weekday digit")
        day = DAY_MAP[day_digit]

        # Vehicle name
        vehicle = VEHICLE_MAP.get(op_centre, f"{op_centre} Mobile Library" if op_centre else "Norfolk Mobile Library")
        vehicles_seen.add(vehicle)

        # Route name
        route_name = f"{vehicle} Route {route_num}"

        # Address
        address = f"{stop_name}, {village}" if stop_name != village else village

        # Stop Type
        stop_type = "Public"
        if "school" in stop_name.lower() or "nursery" in stop_name.lower():
            stop_type = "Private"

        route_key = f"{op_centre} {route_num}"
        # A route cancelled on a date was due to run that day, which fixes its place in the 4-weekly cycle.
        # Routes the notice doesn't list use their 2019 dated visit (the legacy phase was confirmed against the
        # notice for every route that appears in both, bar CEN 114); the rest have no dated reference.
        cancelled = anchors.get(route_key)
        exceptions = ""
        if cancelled:
            if cancelled.strftime("%A") != day:
                raise ValueError(f"{route_key} is a {day} route but was cancelled on {cancelled}")
            start_date = cycle_start(cancelled).isoformat()
            exceptions = cancelled.isoformat()
            anchored.add(route_key)
        else:
            old_dates = {d for d in legacy.get(route_key, set()) if d.strftime("%A") == day}
            if len(old_dates) == 1:
                start_date = cycle_start(next(iter(old_dates))).isoformat()
                legacy_used.add(route_key)
            else:
                start_date = first_visit_date(REFERENCE_DATE, day, "FREQ=WEEKLY;INTERVAL=4", route_name)

        # Timetable link
        timetable_url = f"https://www.norfolk.gov.uk/libraries-local-history-and-archives/libraries/your-local-library/mobile-libraries"

        stops_records.append({
            "Local authority": AUTHORITY_NAME,
            "Local authority code": AUTHORITY_CODE,
            "Mobile name": vehicle,
            "Route": route_name,
            "Community": village,
            "Stop": stop_name,
            "Address": address,
            "Postcode": postcode,
            "GeoX": f"{lng:.5f}" if lng is not None else "",
            "GeoY": f"{lat:.5f}" if lat is not None else "",
            "Day": day,
            "Type": stop_type,
            "Arrival": arr,
            "Departure": dep,
            "Frequency": "FREQ=WEEKLY;INTERVAL=4",
            "Start": start_date,
            "End": "",
            "Exceptions": exceptions,
            "Timetable": timetable_url
        })

        # Update geocache
        if lat and lng:
            if postcode:
                geocache[postcode] = (lat, lng)
                geocache[postcode.replace(" ", "")] = (lat, lng)
            ref_key = f"{AUTHORITY_NAME}:{village}:{stop_name}".lower()
            geocache[ref_key] = (lat, lng)

    print(f"[{SLUG}] Start dates: {len(anchored)} routes from the notice, {len(legacy_used)} from 2019 dated visits")
    if set(anchors) - anchored:
        print(f"[{SLUG}] Notice routes not in the layer: {sorted(set(anchors) - anchored)}")

    # Sort deterministically
    stops_records.sort(key=lambda r: (r["Mobile name"], r["Route"], r["Arrival"], r["Community"], r["Stop"]))

    # Save geocache
    with open(geocache_path, "w", encoding="utf-8") as f:
        json.dump(geocache, f, indent=2)

    # Write CSV
    out_csv = os.path.join("data", f"{SLUG}.csv")
    with open(out_csv, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(SCHEMA_COLUMNS)
        for record in stops_records:
            writer.writerow([sanitize_text(record[TITLE_CASE_MAP[col]]) for col in SCHEMA_COLUMNS])

    print(f"[{SLUG}] Saved {len(stops_records)} stops to {out_csv}")

    # Frictionless validation
    print(f"[{SLUG}] Validating schema compliance...")
    schema = Schema("schemas/mobile-library-stops.json")
    # Clear foreign keys so standalone CSV validation does not fail on external table refs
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
                    "Notes": "Extracted from Norfolk County Council ArcGIS MapServer Layer 16"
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
        for r in rows:
            if r.get("slug") == SLUG or r.get("gss_code") == AUTHORITY_CODE:
                r["status"] = "Active"
                r["dataset_status"] = "Ingested"
                r["stop_count"] = str(len(stops_records))
                r["format"] = "ArcGIS REST MapServer"
                r["source_url"] = ARCGIS_LAYER_URL
                r["notes"] = f"Harvested {len(stops_records)} stops across 81 routes from Norfolk ArcGIS MapServer Layer 16 (Central, Dereham, East Dereham mobile libraries)."
                updated = True
                break

        if updated:
            with open(services_csv, "w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=s_fieldnames)
                writer.writeheader()
                writer.writerows(rows)
            print(f"[{SLUG}] Updated services.csv record for Norfolk.")


if __name__ == "__main__":
    run()
