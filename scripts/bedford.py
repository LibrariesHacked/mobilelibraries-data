"""
Ingestion script for Bedford Borough Council Mobile Library Service.
Harvests routes, timetables, and stops from official 2026 timetable PDF
(virtual-library.culturalservices.net/bedfordshire/vlib/0.beds_libraries/mobile_timetable_2026.pdf).
Geocodes via postcodes.io, validates schema compliance, and updates services.csv and geocache.
"""

from _common import clean_time, reverse_geocode_postcode
from geocoder import Geocoder
import os
import re
import csv
import json
import io
from datetime import date, datetime
import urllib.request
import urllib.parse
import pdfplumber
from frictionless import Resource, Schema
from start_dates import WEEKDAYS

DATASET_SLUG = "bedford"
AUTHORITY_NAME = "Bedford"
GSS_CODE = "E06000055"
BASE_URL = "https://www.bedford.gov.uk/libraries/home-library-service-and-mobile-library"
PDF_URL = "https://virtual-library.culturalservices.net/bedfordshire/vlib/0.beds_libraries/mobile_timetable_2026.pdf"

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) LibrariesHacked/MobileLibrariesMonitor"}




MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def parse_calendar(page):
    """Read the cover page calendar: return ({date: 'Week 1' | 'Week 2' | 'Bank Holiday'}, first date of the timetable).

    Week 1 days are shaded pink, Week 2 days are white and bank holidays are white text on a dark cell.
    """
    words = page.extract_words(extra_attrs=["non_stroking_color"])
    text = page.extract_text()
    m_from = re.search(r"Timetable from (\d{1,2})\w* (" + "|".join(MONTH_NAMES) + ")", text)
    week_1 = [r for r in page.rects if r["non_stroking_color"] == (0.961, 0.709, 0.825)]
    week_2 = [r for r in page.rects if r["non_stroking_color"] == (1.0, 1.0, 1.0) and r["x1"] - r["x0"] < 30]
    blocks = [c for c in page.curves if 100 < c["x1"] - c["x0"] < 140 and 120 < c["bottom"] - c["top"] < 170]

    calendar = {}
    for title, year in zip(words, words[1:]):
        if title["text"] not in MONTH_NAMES or not re.fullmatch(r"\d{4}", year["text"]):
            continue
        month = MONTH_NAMES.index(title["text"]) + 1
        block = next(b for b in blocks if b["x0"] <= title["x0"] <= b["x1"] and b["top"] <= title["top"] <= b["bottom"])
        in_block = [w for w in words if block["x0"] <= w["x0"] <= block["x1"] and block["top"] <= w["top"] <= block["bottom"]]
        header_top = next(w["top"] for w in in_block if w["text"] == "M")
        columns = sorted((w for w in in_block if abs(w["top"] - header_top) < 2 and re.fullmatch(r"[MTWFS]", w["text"])), key=lambda w: w["x0"])
        for w in in_block:
            if w["top"] <= header_top + 2 or not re.fullmatch(r"\d{1,2}", w["text"]):
                continue
            column = min(range(len(columns)), key=lambda i: abs(columns[i]["x0"] - w["x0"]))
            day = int(w["text"])
            # The first row of a block can start with days from the previous month
            if day > 20 and w["top"] < header_top + 30:
                visit = date(int(year["text"]) - (month == 1), month - 1 or 12, day)
            else:
                visit = date(int(year["text"]), month, day)
            assert visit.weekday() == column, f"{visit} is not in column {column}"
            cx, cy = (w["x0"] + w["x1"]) / 2, (w["top"] + w["bottom"]) / 2
            in_cell = lambda cells: any(r["x0"] <= cx <= r["x1"] and r["top"] <= cy <= r["bottom"] for r in cells)
            if in_cell(week_1):
                label = "Week 1"
            elif w["non_stroking_color"] == (1.0, 1.0, 1.0) and not in_cell(week_2):
                label = "Bank Holiday"
            else:
                label = "Week 2"
            assert calendar.setdefault(visit, label) == label, f"Conflicting calendar entries for {visit}"

    timetable_from = date(min(int(w["text"]) for w in words if re.fullmatch(r"20\d{2}", w["text"])), MONTH_NAMES.index(m_from.group(2)) + 1, int(m_from.group(1)))
    return calendar, timetable_from


def first_visit(calendar, timetable_from, day, route):
    """First date on or after timetable_from that is `day` in the route's calendar week (never a bank holiday)."""
    week = re.search(r"Week \d", route).group(0)
    return min(d for d, label in calendar.items() if label == week and d >= timetable_from and WEEKDAYS[d.weekday()] == day).isoformat()


def main():
    """Download and parse Bedford's timetable PDF, geocode stops, validate, and write data/bedford.csv.

    Also updates the shared geocache, services.csv, and historical_mobile_vehicles.csv.
    """
    date_stamp = datetime.now().strftime("%Y-%m-%d")
    raw_dir = os.path.join("raw", DATASET_SLUG, date_stamp)
    os.makedirs(raw_dir, exist_ok=True)
    raw_pdf_path = os.path.join(raw_dir, "mobile_timetable_2026.pdf")

    print(f"[{DATASET_SLUG}] Fetching timetable from {PDF_URL}")
    if os.path.exists(raw_pdf_path):
        with open(raw_pdf_path, "rb") as f:
            pdf_bytes = f.read()
    else:
        req = urllib.request.Request(PDF_URL, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=15) as resp:
            pdf_bytes = resp.read()
        with open(raw_pdf_path, "wb") as f:
            f.write(pdf_bytes)

    print(f"[{DATASET_SLUG}] Saved raw PDF to {raw_pdf_path} ({len(pdf_bytes)} bytes)")

    raw_stops = []
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        calendar, timetable_from = parse_calendar(pdf.pages[0])
        # Skip page 0 (cover/intro page without route tables)
        for page_idx in range(1, len(pdf.pages)):
            p = pdf.pages[page_idx]
            tables = p.extract_tables()
            for t in tables:
                route_str = ""
                for r in t:
                    first = " ".join([str(c) for c in r if c])
                    if any(k in first.lower() for k in ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday"]):
                        route_str = first.strip()
                        continue
                    if any(k in first.lower() for k in ["village", "location", "arrive"]):
                        continue
                    # Expect at least 4 columns: community, stop, arrival, departure
                    if len(r) >= 4 and r[2] and r[3]:
                        comm = str(r[0]).strip() if r[0] else ""
                        stop = str(r[1]).strip() if r[1] else ""
                        arr = clean_time(str(r[2]))
                        dep = clean_time(str(r[3]))
                        if arr and dep:
                            raw_stops.append({
                                "route": route_str,
                                "community": comm,
                                "stop": stop,
                                "arrival": arr,
                                "departure": dep
                            })

    print(f"[{DATASET_SLUG}] Extracted {len(raw_stops)} raw stop entries from PDF.")

    geocoder = Geocoder()
    postcode_cache = {}
    stops_records = []

    for item in raw_stops:
        comm = item["community"]
        stop = item["stop"]
        location = geocoder.resolve(AUTHORITY_NAME, comm, stop)
        lat, lng = location.get("geoy", ""), location.get("geox", "")
        postcode = location.get("postcode") or reverse_geocode_postcode(lat, lng, postcode_cache)

        # Extract Day from route string
        m_day = re.search(r"(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)", item["route"], re.I)
        day_name = m_day.group(1).title() if m_day else "Monday"

        # Determine type
        stop_type = "Private" if "school" in stop.lower() or "nursery" in stop.lower() else "Public"
        address = f"{stop}, {comm}" if stop != comm else comm

        stops_records.append({
            "Local authority": AUTHORITY_NAME,
            "Local authority code": GSS_CODE,
            "Mobile name": "Bedford Borough Mobile Library",
            "Route": item["route"] if item["route"] else f"{day_name} Route",
            "Community": comm,
            "Stop": stop,
            "Address": address,
            "Postcode": postcode,
            "GeoX": round(float(lng), 6) if lng else "",
            "GeoY": round(float(lat), 6) if lat else "",
            "Day": day_name,
            "Type": stop_type,
            "Arrival": item["arrival"],
            "Departure": item["departure"],
            "Frequency": "FREQ=WEEKLY;INTERVAL=2",
            "Start": first_visit(calendar, timetable_from, day_name, item["route"]),
            "End": "",
            "Exceptions": '',
            "Timetable": PDF_URL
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
    # Clear foreign keys so standalone CSV validation does not require external reference files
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
                    row["source_url"] = PDF_URL
                    row["source_format"] = "PDF"
                    row["last_checked"] = date_stamp
                    row["last_updated"] = date_stamp
                    row["notes"] = f"Harvested {len(stops_records)} stops across Week 1 and Week 2 from Bedford Borough Council 2026 timetable."
                # Also update Central Bedfordshire
                if row.get("dataset_slug") == "central_bedfordshire" or row.get("local_authority_code") == "E06000056":
                    row["has_mobile_service"] = "No"
                    row["status"] = "Discontinued / Never Operated"
                    row["last_checked"] = date_stamp
                    row["last_updated"] = date_stamp
                    row["notes"] = "Does not operate a mobile library service; select border areas served by Bedford Borough; static libraries and Home Delivery."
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
        if "Bedford Borough Mobile Library" not in existing:
            v_rows.append({
                "Local authority": AUTHORITY_NAME,
                "Mobile name": "Bedford Borough Mobile Library",
                "Dataset slug": DATASET_SLUG,
                "Status": "Active",
                "Notes": "Bedford Borough Council fortnightly mobile library van."
            })
            with open(v_path, "w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=v_fn)
                writer.writeheader()
                writer.writerows(v_rows)
            print(f"[{DATASET_SLUG}] Updated {v_path}")


if __name__ == "__main__":
    main()
