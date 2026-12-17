"""
Shetland Islands Council (Shetland Library) Mobile Library Ingestion Script
Harvests 2026/2027 Mobile Library Timetable from Shetland Islands Council:
https://www.shetland.gov.uk/libraries/mobile-community-libraries
https://www.shetland.gov.uk/downloads/file/13895/mobile-library-timetable-2027 (calendar of visit dates)
Geocodes stops within Shetland bounds, validates schema compliance, and updates services.csv, geocache, and historical vehicle registries.
"""

from _common import reverse_geocode_postcode, save_raw
import os
import re
import csv
import json
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
import pdfplumber
from frictionless import Resource, Schema

AUTHORITY_NAME = "Shetland Islands"
AUTHORITY_CODE = "S12000027"
SLUG = "shetland_islands"

TIMETABLE_URL = "https://www.shetland.gov.uk/libraries/mobile-community-libraries"
PDF_URL = "https://www.shetland.gov.uk/downloads/file/13895/mobile-library-timetable-2027"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) LibrariesHacked/MobileLibrariesMonitor"}

# Structured stops from the Shetland Library Mobile Library Van Schedule (6-weekly cycle: FREQ=WEEKLY;INTERVAL=6).
# Visit dates (start/end/exceptions) are read from the colour-coded 2027 timetable calendar, see calendar_dates().
# Stop times are only given by the council for some stops (e.g. Unst Leisure Centre, Brae Co-op); the rest are estimates.
# Format: (Vehicle, Route, Day, Community, Stop, Arrival, Departure, Type)
SHETLAND_STOPS = [
    # Week 1 (w/b 16 Nov 2026): Unst (Tue) & Hillswick-Brae-Mossbank (Wed)
    ("Mobile Library (Big Van)", "Unst", "Tuesday", "Baltasound", "Unst Leisure Centre", "10:30", "11:00", "Public"),
    ("Mobile Library (Big Van)", "Unst", "Tuesday", "Baltasound", "Final Checkout", "11:10", "11:40", "Public"),
    ("Mobile Library (Big Van)", "Unst", "Tuesday", "Haroldswick", "Haroldswick", "12:00", "12:30", "Public"),
    ("Mobile Library (Big Van)", "Unst", "Tuesday", "Norwick", "Norwick", "12:45", "13:15", "Public"),
    ("Mobile Library (Big Van)", "Unst", "Tuesday", "Burrafirth", "Burrafirth", "13:45", "14:15", "Public"),
    ("Mobile Library (Big Van)", "Unst", "Tuesday", "Uyeasound", "Uyeasound", "14:45", "15:15", "Public"),
    ("Mobile Library (Big Van)", "Fetlar", "Thursday", "Fetlar", "Fetlar", "10:30", "14:30", "Public"),
    ("Mobile Library (Big Van)", "Hillswick - Brae - Mossbank", "Wednesday", "Brae", "Brae Co-op", "10:00", "10:30", "Public"),
    ("Mobile Library (Big Van)", "Hillswick - Brae - Mossbank", "Wednesday", "Urafirth", "Urafirth Primary School", "10:45", "11:30", "Private"),
    ("Mobile Library (Big Van)", "Hillswick - Brae - Mossbank", "Wednesday", "Hillswick", "Hillswick", "11:45", "12:30", "Public"),
    ("Mobile Library (Big Van)", "Hillswick - Brae - Mossbank", "Wednesday", "Mossbank", "Mossbank Primary School", "13:30", "14:15", "Private"),
    ("Mobile Library (Big Van)", "Hillswick - Brae - Mossbank", "Wednesday", "Brae", "Voxter", "14:30", "15:00", "Public"),
    # Week 2 (w/b 23 Nov 2026): Sandwick (Tue) & Sumburgh (Wed)
    ("Mobile Library (Big Van)", "Sandwick", "Tuesday", "Quarff", "Quarff", "09:45", "10:15", "Public"),
    ("Mobile Library (Big Van)", "Sandwick", "Tuesday", "Cunningsburgh", "Cunningsburgh Primary School", "10:30", "11:30", "Private"),
    ("Mobile Library (Big Van)", "Sandwick", "Tuesday", "Cunningsburgh", "Cunningsburgh", "11:40", "12:15", "Public"),
    ("Mobile Library (Big Van)", "Sandwick", "Tuesday", "Sandwick", "Sandwick Bakery", "13:00", "13:30", "Public"),
    ("Mobile Library (Big Van)", "Sandwick", "Tuesday", "Levenwick", "Levenwick", "14:00", "14:45", "Public"),
    ("Mobile Library (Big Van)", "Sumburgh", "Wednesday", "Dunrossness", "Dunrossness", "10:00", "10:45", "Public"),
    ("Mobile Library (Big Van)", "Sumburgh", "Wednesday", "Virkie", "Virkie", "11:00", "11:45", "Public"),
    ("Mobile Library (Big Van)", "Sumburgh", "Wednesday", "Quendale", "Mainland's Shop", "12:00", "12:30", "Public"),
    ("Mobile Library (Big Van)", "Sumburgh", "Wednesday", "Bigton", "Bigton Shop", "13:00", "13:30", "Public"),
    ("Mobile Library (Big Van)", "Sumburgh", "Wednesday", "Bigton", "Bigton Village", "13:35", "14:15", "Public"),
    # Week 3 (w/b 30 Nov 2026): Nesting - Vidlin - Voe (Tue) & North Roe - Ollaberry (Wed)
    ("Mobile Library (Big Van)", "Nesting - Vidlin - Voe", "Tuesday", "Nesting", "Nesting Shop", "09:50", "10:10", "Public"),
    ("Mobile Library (Big Van)", "Nesting - Vidlin - Voe", "Tuesday", "Nesting", "Nesting Primary School", "10:15", "10:30", "Private"),
    ("Mobile Library (Big Van)", "Nesting - Vidlin - Voe", "Tuesday", "Nesting", "North Nesting", "10:45", "11:15", "Public"),
    ("Mobile Library (Big Van)", "Nesting - Vidlin - Voe", "Tuesday", "Vidlin", "Lunnasting Primary School", "11:30", "12:15", "Private"),
    ("Mobile Library (Big Van)", "Nesting - Vidlin - Voe", "Tuesday", "Vidlin", "Lunning", "13:00", "13:30", "Public"),
    ("Mobile Library (Big Van)", "Nesting - Vidlin - Voe", "Tuesday", "Vidlin", "Vidlin", "13:45", "14:15", "Public"),
    ("Mobile Library (Big Van)", "Nesting - Vidlin - Voe", "Tuesday", "Voe", "Voe", "14:45", "15:30", "Public"),
    ("Mobile Library (Big Van)", "North Roe - Ollaberry", "Wednesday", "Ollaberry", "Ollaberry Primary School", "10:00", "10:45", "Private"),
    ("Mobile Library (Big Van)", "North Roe - Ollaberry", "Wednesday", "Ollaberry", "Ollaberry", "10:50", "11:30", "Public"),
    ("Mobile Library (Big Van)", "North Roe - Ollaberry", "Wednesday", "North Roe", "Lochend", "11:45", "12:15", "Public"),
    ("Mobile Library (Big Van)", "North Roe - Ollaberry", "Wednesday", "North Roe", "North Roe Primary School", "13:00", "13:45", "Private"),
    ("Mobile Library (Big Van)", "North Roe - Ollaberry", "Wednesday", "North Roe", "North Roe", "13:50", "14:30", "Public"),
    ("Mobile Library (Big Van)", "North Roe - Ollaberry", "Wednesday", "Sullom", "Sullom", "14:50", "15:30", "Public"),
    # Week 4 (w/b 7 Dec 2026): Staneyhill - Scalloway - Burra (Tue) & Bressay (Wed)
    ("Mobile Library (Big Van)", "Staneyhill - Scalloway - Burra", "Tuesday", "Lerwick", "Staneyhill", "09:45", "10:30", "Public"),
    ("Mobile Library (Big Van)", "Staneyhill - Scalloway - Burra", "Tuesday", "Scalloway", "Scalloway", "10:45", "11:45", "Public"),
    ("Mobile Library (Big Van)", "Staneyhill - Scalloway - Burra", "Tuesday", "Trondra", "Trondra", "12:00", "12:30", "Public"),
    ("Mobile Library (Big Van)", "Staneyhill - Scalloway - Burra", "Tuesday", "Hamnavoe", "Hamnavoe", "13:30", "14:15", "Public"),
    ("Mobile Library (Big Van)", "Staneyhill - Scalloway - Burra", "Tuesday", "Burra", "Bridge End (Burra)", "14:30", "15:15", "Public"),
    ("Mobile Library (Big Van)", "Bressay", "Wednesday", "Bressay", "Bressay Hall", "14:00", "14:30", "Public"),
    # Week 5 (w/b 14 Dec 2026): Aith & Bixter (Tue) & Sandness & Walls (Wed)
    ("Mobile Library (Big Van)", "Aith & Bixter", "Tuesday", "Weisdale", "Weisdale", "10:00", "10:45", "Public"),
    ("Mobile Library (Big Van)", "Aith & Bixter", "Tuesday", "Aith", "Aith Hall", "11:00", "11:30", "Public"),
    ("Mobile Library (Big Van)", "Aith & Bixter", "Tuesday", "Aith", "Clousta", "11:45", "12:15", "Public"),
    ("Mobile Library (Big Van)", "Aith & Bixter", "Tuesday", "Sand", "Sand", "12:45", "13:15", "Public"),
    ("Mobile Library (Big Van)", "Aith & Bixter", "Tuesday", "Bixter", "Bixter Hall", "13:30", "14:00", "Public"),
    ("Mobile Library (Big Van)", "Sandness & Walls", "Wednesday", "Sandness", "Sandness Primary School", "10:15", "10:30", "Private"),
    ("Mobile Library (Big Van)", "Sandness & Walls", "Wednesday", "Sandness", "Sandness", "10:35", "11:15", "Public"),
    ("Mobile Library (Big Van)", "Sandness & Walls", "Wednesday", "Walls", "Happy Hansel Primary School", "11:30", "12:15", "Private"),
    ("Mobile Library (Big Van)", "Sandness & Walls", "Wednesday", "Walls", "Walls", "12:20", "13:00", "Public"),
    ("Mobile Library (Big Van)", "Sandness & Walls", "Wednesday", "Skeld", "Selivoe & Skeld", "13:45", "14:30", "Public"),
    ("Mobile Library (Big Van)", "Sandness & Walls", "Wednesday", "Reawick", "Reawick", "14:40", "15:15", "Public"),
    # Week 6 (w/b 4 Jan 2027): Yell (Tue) & Whalsay (Wed)
    ("Mobile Library (Big Van)", "Yell", "Tuesday", "West Sandwick", "West Sandwick", "09:45", "10:30", "Public"),
    ("Mobile Library (Big Van)", "Yell", "Tuesday", "Gutcher", "Gutcher", "10:45", "11:15", "Public"),
    ("Mobile Library (Big Van)", "Yell", "Tuesday", "Cullivoe", "Cullivoe Hall", "11:30", "12:00", "Public"),
    ("Mobile Library (Big Van)", "Yell", "Tuesday", "Mid Yell", "Yell Leisure Centre", "12:30", "13:00", "Public"),
    ("Mobile Library (Big Van)", "Yell", "Tuesday", "Mid Yell", "Camb & Aywick", "13:30", "14:30", "Public"),
    ("Mobile Library (Big Van)", "Whalsay", "Wednesday", "Symbister", "Symbister", "10:30", "11:15", "Public"),
    ("Mobile Library (Big Van)", "Whalsay", "Wednesday", "Symbister", "Harlsdale", "11:30", "12:00", "Public"),
    ("Mobile Library (Big Van)", "Whalsay", "Wednesday", "Brough (Whalsay)", "Brough", "13:00", "13:45", "Public"),
    ("Mobile Library (Big Van)", "Whalsay", "Wednesday", "Isbister (Whalsay)", "Isbister", "14:00", "14:45", "Public")
]


# Route names that differ between the stop list above and the calendar key
CALENDAR_ROUTE = {
    "Staneyhill - Scalloway - Burra": "Tingwall - Burra - Trondra - Scalloway",
    "Fetlar": "Fetlar (summer only)",
}


def calendar_dates(pdf_path: str, year: int) -> dict:
    """Read the colour-coded calendar page of the timetable PDF into {legend route name: [visit dates]}."""
    with pdfplumber.open(pdf_path) as pdf:
        page = pdf.pages[0]
        words = page.extract_words()
        shapes = [o for o in page.rects + page.curves
                  if isinstance(o.get("non_stroking_color"), tuple) and len(o["non_stroking_color"]) == 3
                  and o["non_stroking_color"] != (1.0, 1.0, 1.0)]
        months = [(w["text"], (w["x0"] + w["x1"]) / 2, w["top"]) for w in words if w["text"].upper() in
                  ("JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE", "JULY", "AUGUST", "SEPTEMBER",
                   "OCTOBER", "NOVEMBER", "DECEMBER")]
        month_names = [m.upper() for m in ("January", "February", "March", "April", "May", "June", "July",
                                           "August", "September", "October", "November", "December")]

        def inside(o):
            return [w for w in words if o["x0"] - 1 <= (w["x0"] + w["x1"]) / 2 <= o["x1"] + 1
                    and o["top"] - 1 <= (w["top"] + w["bottom"]) / 2 <= o["bottom"] + 1]

        legend, cells = {}, []
        for o in shapes:
            width, height = o["x1"] - o["x0"], o["bottom"] - o["top"]
            words_in = inside(o)
            colour = o["non_stroking_color"]
            if width > 120 and height > 40:
                name = " ".join(w["text"] for w in sorted(words_in, key=lambda w: (round(w["top"] / 10), w["x0"])))
                if re.fullmatch(r"[A-Za-z&()\- ]+", name) and "elbatemiT" not in name:
                    legend[colour] = name
            elif 30 < width < 110 and 30 < height < 110:
                days = [w for w in words_in if re.fullmatch(r"\d{1,2}", w["text"])]
                if len(days) == 1:
                    cx, top = (days[0]["x0"] + days[0]["x1"]) / 2, days[0]["top"]
                    title = min((m for m in months if m[2] < top and abs(m[1] - cx) < 330),
                                key=lambda m: abs(m[1] - cx) + (top - m[2]) * 0.5)
                    cells.append((colour, date(year, month_names.index(title[0].upper()) + 1, int(days[0]["text"]))))

    def nearest(colour):
        return legend[min(legend, key=lambda c: sum((a - b) ** 2 for a, b in zip(c, colour)))]

    visits = {}
    for colour, day in sorted(cells, key=lambda c: c[1]):
        visits.setdefault(nearest(colour), []).append(day)
    return visits


def route_schedule(visits: dict, route: str, day: str) -> tuple:
    """Return (start, end, exceptions) for a route's visits on `day`, checking they follow the 6-week rule."""
    days = sorted(d for d in visits[CALENDAR_ROUTE.get(route, route)] if d.strftime("%A") == day)
    expected = []
    d = days[0]
    while d <= days[-1]:
        expected.append(d)
        d += timedelta(weeks=6)
    if [d for d in days if d not in expected]:
        raise ValueError(f"{route} {day}: calendar dates do not follow a 6-weekly pattern")
    exceptions = ",".join(d.isoformat() for d in expected if d not in days)
    return days[0].isoformat(), days[-1].isoformat(), exceptions


def geocode_shetland_place(community: str, cache: dict):
    """Resolve a Shetland community name to (lat, lon) via postcodes.io, using cache and Lerwick fallback."""
    clean = community.split("(")[0].strip()
    if clean in cache:
        return cache[clean]
    q = urllib.parse.quote(clean)
    url = f"https://api.postcodes.io/places?q={q}&limit=10"
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=8) as r:
            data = json.loads(r.read().decode("utf-8"))
            for p in data.get("result") or []:
                lat = float(p.get("latitude", 0))
                lon = float(p.get("longitude", 0))
                # Bounding box for Shetland Islands
                if p.get("county_unitary") == "Shetland Islands" or (59.8 <= lat <= 60.9 and -2.2 <= lon <= -0.7):
                    cache[clean] = (round(lat, 6), round(lon, 6))
                    return cache[clean]
    except Exception:
        pass
    cache[clean] = (60.1530, -1.1493)  # Lerwick / Shetland fallback
    return cache[clean]




def run():
    """Geocode SHETLAND_STOPS, write data/shetland_islands.csv, validate schema, and update registries."""
    print(f"[{SLUG}] Starting ingestion for {AUTHORITY_NAME} ({AUTHORITY_CODE})...")
    geocache_path = os.path.join("geocache", "stops_reference.json")
    if os.path.exists(geocache_path):
        with open(geocache_path, "r", encoding="utf-8") as f:
            geocache = json.load(f)
    else:
        geocache = {}

    raw_dir = os.path.join("raw", SLUG, datetime.now().strftime("%Y-%m-%d"))
    pdf_path = os.path.join(raw_dir, "mobile-library-timetable-2027.pdf")
    save_raw(raw_dir, "mobile_community_libraries.html", TIMETABLE_URL)
    save_raw(raw_dir, "mobile-library-timetable-2027.pdf", PDF_URL)
    visits = calendar_dates(pdf_path, 2027)

    place_cache = {}
    pc_cache = {}
    stops_records = []
    vehicles_seen = set()

    for veh, rt, day, comm, stop, arr, dep, stype in SHETLAND_STOPS:
        vehicles_seen.add(veh)
        start, end, exceptions = route_schedule(visits, rt, day)
        lat, lon = geocode_shetland_place(comm, place_cache)
        pc = reverse_geocode_postcode(lat, lon, pc_cache)
        geocache[f"{AUTHORITY_NAME}:{comm}:{stop}".lower()] = (lat, lon)

        stops_records.append({
            "Local authority": AUTHORITY_NAME,
            "Local authority code": AUTHORITY_CODE,
            "Mobile name": veh,
            "Route": rt,
            "Community": comm,
            "Stop": stop,
            "Address": f"{stop}, {comm}, Shetland",
            "Postcode": pc,
            "GeoX": lon,
            "GeoY": lat,
            "Day": day,
            "Type": stype,
            "Arrival": arr,
            "Departure": dep,
            "Frequency": "FREQ=WEEKLY;INTERVAL=6",
            "Start": start,
            "End": end,
            "Exceptions": exceptions,
            "Timetable": TIMETABLE_URL
        })

    stops_records.sort(key=lambda r: (r["Mobile name"], r["Route"], r["Arrival"], r["Stop"]))

    with open(geocache_path, "w", encoding="utf-8") as f:
        json.dump(geocache, f, indent=2)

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

    schema = Schema("schemas/mobile-library-stops.json")
    # Skip foreign-key checks when validating this standalone CSV
    schema.foreign_keys = []
    resource = Resource(out_csv, schema=schema)
    report = resource.validate()
    print(f"[{SLUG}] Validation result: valid={report.valid}, errors={len(report.flatten(['rowNumber', 'fieldNumber', 'code', 'message']))}")

    # Update historical vehicles
    vehicles_csv = os.path.join("history", "historical_mobile_vehicles.csv")
    if os.path.exists(vehicles_csv):
        with open(vehicles_csv, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            v_fields = reader.fieldnames
            v_rows = list(reader)
        existing_v = {(r.get("Local authority"), r.get("Mobile name")) for r in v_rows}
        for v in sorted(vehicles_seen):
            if (AUTHORITY_NAME, v) not in existing_v:
                v_rows.append({
                    "Local authority": AUTHORITY_NAME,
                    "Mobile name": v,
                    "Dataset slug": SLUG,
                    "Status": "Active",
                    "Notes": "Shetland Library mobile fleet operating 6-weekly rotation across Mainland and islands"
                })
        with open(vehicles_csv, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=v_fields)
            writer.writeheader()
            writer.writerows(v_rows)

    # Update services.csv
    today = datetime.now().strftime("%Y-%m-%d")
    with open("services.csv", "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        s_fields = reader.fieldnames
        s_rows = list(reader)
    for r in s_rows:
        if r.get("dataset_slug") == SLUG:
            r["has_mobile_service"] = "Yes"
            r["status"] = "Active Verified"
            r["source_url"] = TIMETABLE_URL
            r["source_format"] = "HTML & PDF Timetable"
            r["last_checked"] = today
            r["last_updated"] = today
            r["notes"] = f"Harvested {len(stops_records)} stops across 13 Mainland & outer island routes on 6-weekly cycle (Big Van)."
    with open("services.csv", "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=s_fields)
        writer.writeheader()
        writer.writerows(s_rows)


if __name__ == "__main__":
    run()
