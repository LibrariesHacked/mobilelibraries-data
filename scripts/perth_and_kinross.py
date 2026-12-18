"""
Ingestion script for Perth and Kinross Council Mobile Library Service.
Harvests schedules from Culture Perth & Kinross (culturepk.org.uk/library/mobile-library),
cross-references historical geocache and Nominatim/postcodes.io, validates schema compliance,
and updates services.csv and geocache.
"""

from _common import cached_reviewed_location, clean_time, create_mobile_library_file, get_html, parse_time_range, reverse_geocode_postcode
from geocoder import Geocoder
from location_overrides import find_override
import os
import re
import csv
import json
import time
from datetime import datetime
import urllib.request
import urllib.parse
from bs4 import BeautifulSoup
from frictionless import Resource, Schema

DATASET_SLUG = "perth_and_kinross"
AUTHORITY_NAME = "Perth and Kinross"
GSS_CODE = "S12000048"
SOURCE_URL = "https://www.culturepk.org.uk/library/mobile-library/"

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) LibrariesHacked/MobileLibrariesMonitor"}










def geocode_nominatim(query: str) -> tuple:
    """Fallback geocode via Nominatim."""
    url = f"https://nominatim.openstreetmap.org/search?q={urllib.parse.quote(query)}&format=json&countrycodes=gb&limit=1"
    req = urllib.request.Request(url, headers={"User-Agent": "LibrariesHacked/MobileLibrariesIngest"})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if data:
                return float(data[0]["lat"]), float(data[0]["lon"])
    except Exception:
        pass
    return None, None


def main():
    """Scrape Perth and Kinross timetables, geocode stops, write data/perth_and_kinross.csv, and validate."""
    date_stamp = datetime.now().strftime("%Y-%m-%d")
    raw_dir = os.path.join("raw", DATASET_SLUG, date_stamp)
    os.makedirs(raw_dir, exist_ok=True)
    raw_file = os.path.join(raw_dir, "mobile_library.html")

    print(f"[{DATASET_SLUG}] Fetching {SOURCE_URL}...")
    if os.path.exists(raw_file):
        with open(raw_file, "r", encoding="utf-8") as f:
            html = f.read()
    else:
        html = get_html(SOURCE_URL)
        with open(raw_file, "w", encoding="utf-8") as f:
            f.write(html)

    soup = BeautifulSoup(html, "html.parser")

    # Load geocache
    geocache_path = os.path.join("geocache", "stops_reference.json")
    if os.path.exists(geocache_path):
        with open(geocache_path, "r", encoding="utf-8") as f:
            geocache = json.load(f)
    else:
        geocache = {}

    def match_geocache(comm, stp):
        """Return (lat, lon, postcode) from geocache for a community and stop, or (None, None, '')."""
        # Strip non-alphanumeric chars to match normalised geocache keys
        c_clean = re.sub(r"[^a-z0-9]", "", comm.lower())
        s_clean = re.sub(r"[^a-z0-9]", "", stp.lower())
        candidates = [
            f"perthandkinross::{s_clean}::{c_clean}",
            f"perthandkinross::{c_clean}::{s_clean}",
            f"perthandkinross::{s_clean}",
            f"perthandkinross::{c_clean}"
        ]
        for cand in candidates:
            res = geocache.get(cand)
            if isinstance(res, dict):
                return res.get("geoy") or res.get("latitude"), res.get("geox") or res.get("longitude"), res.get("postcode", "")
        # partial check
        for k, v in geocache.items():
            if "perth" in k and c_clean in k and isinstance(v, dict):
                return v.get("geoy") or v.get("latitude"), v.get("geox") or v.get("longitude"), v.get("postcode", "")
        return None, None, ""

    postcode_cache = {}
    shared_geocoder = Geocoder()
    stops_records = []

    tables = soup.find_all("table")
    print(f"[{DATASET_SLUG}] Found {len(tables)} timetable tables.")

    for t in tables:
        h4 = t.find_previous("h4")
        h2 = t.find_previous("h2")
        p = t.find_previous("p")

        h4_text = h4.get_text(strip=True) if h4 else ""
        h2_text = h2.get_text(strip=True) if h2 else ""
        p_text = p.get_text(strip=True) if p else ""

        # Determine Mobile vehicle
        if "Mobile One" in h4_text or "Mobile 1" in h4_text:
            mobile_name = "Mobile One"
        elif "Mobile Two" in h4_text or "Mobile 2" in h4_text:
            mobile_name = "Mobile Two"
        else:
            mobile_name = "Mobile Library"

        # Determine Week and Day
        m_week = re.search(r"Week\s*(\w+)", h4_text, re.I)
        week_str = m_week.group(0).title() if m_week else "Week 1"

        m_day = re.search(r"^(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)", h2_text, re.I)
        day_str = m_day.group(1).title() if m_day else "Monday"

        route_name = f"{week_str} {day_str}"
        m_year = re.search(r"\b(20\d\d)\b", h4_text)
        block_year = int(m_year.group(1)) if m_year else None
        if block_year:
            # The council publishes separate seasonal blocks (e.g. 2026, 2027) with different dates
            route_name = f"{route_name} {block_year}"

        # Parse dates
        # e.g. '2 Jun / 23 Jun / 14 Jul / 4 Aug / 25 Aug / 15 Sep / 6 Oct / 27 Oct / 17 Nov / 8 Dec'
        date_tokens = [d.strip() for d in re.split(r"[/,]", p_text) if re.search(r"\d+\s+[A-Za-z]+", d)]
        parsed_dates = []
        today = datetime.now()
        for dt_str in date_tokens:
            try:
                # The page gives day and month only: use the year in the block heading
                year = block_year or today.year
                d_obj = datetime.strptime(f"{' '.join(dt_str.split())} {year}", "%d %b %Y")
                if not block_year:
                    if (today - d_obj).days > 180:
                        d_obj = d_obj.replace(year=today.year + 1)
                    elif (d_obj - today).days > 180:
                        d_obj = d_obj.replace(year=today.year - 1)
                parsed_dates.append(d_obj)
            except Exception:
                pass

        if parsed_dates:
            sorted_dates = sorted(parsed_dates)
            start_date = sorted_dates[0].strftime("%Y-%m-%d")
            end_date = sorted_dates[-1].strftime("%Y-%m-%d")
        else:
            start_date = "2026-06-01"
            end_date = ""

        frequency = "FREQ=WEEKLY;INTERVAL=3"

        for tr in t.find_all("tr"):
            tds = [" ".join(td.get_text(" ", strip=True).replace("\xa0", " ").split()) for td in tr.find_all(["td", "th"])]
            if len(tds) < 2 or "stop name" in tds[0].lower():
                continue

            # Tidy council typing: drop notes like "*6 month trial*", stray spaces before commas
            raw_stop = re.sub(r"\s*\*[^*]*\*", "", tds[0]).replace(" ,", ",").strip()
            # Fix split digits such as "15.30 -1 6.00" (council typo for 16.00)
            raw_time = re.sub(r"(?<=\d)\s*([:.])\s*(?=\d)", r"\1", re.sub(r"(?<=\d)\s+(?=\d)", "", tds[1])).strip()

            if not raw_stop or not raw_time:
                continue

            if "," in raw_stop:
                parts = raw_stop.split(",", 1)
                community = parts[0].strip()
                stop_name = parts[1].strip()
            else:
                community = raw_stop
                stop_name = raw_stop

            # The 2027 block lists "Hanover Gardens" without its town; the 2026 block has it as Scone
            if raw_stop.lower() == "hanover gardens":
                community, stop_name = "Scone", "Hanover Gardens"

            address = f"{stop_name}, {community}" if stop_name != community else community

            arrival, departure = parse_time_range(raw_time)

            reference = (find_override(shared_geocoder.manual_pins, AUTHORITY_NAME, community, stop_name)
                         or cached_reviewed_location(geocache, AUTHORITY_NAME, community, stop_name))
            if reference:
                lat, lng, pc = reference["geoy"], reference["geox"], reference.get("postcode", "")
            else:
                lat, lng, pc = match_geocache(community, stop_name)

            if not lat or not lng:
                # Fallback to the shared geocoder (postcode, street/landmark, then town centre),
                # retrying with the place name alone, then its first word (e.g. "Errol (near school)" -> "Errol")
                base = re.sub(r"\s*\(.*?\)", "", community).strip() or community
                for comm_try in dict.fromkeys([community, base, base.split()[0]]):
                    res = shared_geocoder.resolve(AUTHORITY_NAME, comm_try, stop_name)
                    lat, lng = res.get("geoy") or None, res.get("geox") or None
                    if lat and lng:
                        pc = pc or res.get("postcode", "")
                        break
            if not lat or not lng:
                # Fallback to Nominatim
                lat, lng = geocode_nominatim(f"{stop_name}, {community}, Perth and Kinross, Scotland")
                if not lat:
                    lat, lng = geocode_nominatim(f"{community}, Perth and Kinross, Scotland")
                time.sleep(0.5)

            if lat and lng and not pc and not reference:
                pc = reverse_geocode_postcode(float(lat), float(lng), postcode_cache)

            stops_records.append({
                "Local authority": AUTHORITY_NAME,
                "Local authority code": GSS_CODE,
                "Mobile name": mobile_name,
                "Route": route_name,
                "Community": community,
                "Stop": stop_name,
                "Address": address,
                "Postcode": pc,
                "GeoX": round(float(lng), 6) if lng else "",
                "GeoY": round(float(lat), 6) if lat else "",
                "Day": day_str,
                "Type": "Public",
                "Arrival": arrival,
                "Departure": departure,
                "Frequency": frequency,
                "Start": start_date,
                "End": end_date,
                "Exceptions": "",
                "Timetable": SOURCE_URL
            })

    # Keep only the latest non-expired seasonal block per (Mobile name, base Route) so miles/stops are never double-counted
    today_str = datetime.now().strftime("%Y-%m-%d")
    best_end_by_route = {}
    for s in stops_records:
        base_route = re.sub(r"\s+20\d\d$", "", s["Route"])
        k = (s["Mobile name"], base_route)
        end_v = s.get("End", "") or ""
        if k not in best_end_by_route or end_v > best_end_by_route[k]:
            best_end_by_route[k] = end_v

    filtered_records = []
    for s in stops_records:
        base_route = re.sub(r"\s+20\d\d$", "", s["Route"])
        k = (s["Mobile name"], base_route)
        end_v = s.get("End", "") or ""
        if end_v == best_end_by_route[k] and (not end_v or end_v >= today_str):
            s["Route"] = base_route
            filtered_records.append(s)
    stops_records = filtered_records

    print(f"[{DATASET_SLUG}] Extracted {len(stops_records)} stop records.")

    # Write output CSV
    output_path = os.path.join("data", f"{DATASET_SLUG}.csv")
    fieldnames = [
        "Local authority", "Local authority code", "Mobile name", "Route", "Community",
        "Stop", "Address", "Postcode", "GeoX", "GeoY", "Day", "Type", "Arrival",
        "Departure", "Frequency", "Start", "End", "Exceptions", "Timetable"
    ]

    create_mobile_library_file(f"{DATASET_SLUG}.csv", stops_records)

    print(f"[{DATASET_SLUG}] Saved dataset to {output_path}")

    # Frictionless validation
    print(f"[{DATASET_SLUG}] Validating schema compliance...")
    schema = Schema("schemas/mobile-library-stops.json")
    # Skip foreign-key checks because services.csv is validated separately
    schema.foreign_keys = []
    resource = Resource(output_path, schema=schema)
    report = resource.validate()
    print(f"[{DATASET_SLUG}] Validation result: valid={report.valid}, errors={len(report.flatten(['rowNumber', 'fieldNumber', 'code', 'message']))}")
    if not report.valid:
        for err in report.flatten(['rowNumber', 'fieldNumber', 'code', 'message'])[:10]:
            print("  ", err)

    # Update geocache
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
                    row["status"] = "Active Verified"
                    row["source_url"] = SOURCE_URL
                    row["source_format"] = "HTML"
                    row["last_checked"] = date_stamp
                    row["last_updated"] = date_stamp
                    row["notes"] = f"Harvested {len(stops_records)} stops across {len({s['Mobile name'] + s['Route'] for s in stops_records})} routes from Culture Perth & Kinross on {date_stamp}."
                rows.append(row)
        with open(services_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fn)
            writer.writeheader()
            writer.writerows(rows)
        print(f"[{DATASET_SLUG}] Updated {services_path}")


if __name__ == "__main__":
    main()
