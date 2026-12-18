"""
Kent County Council Mobile Library Ingestion Script
Harvests all mobile library stops from Kent County Council HTML Directory:
https://local.kent.gov.uk/kb5/kent/directory/results.page?communitychannel=8
Writes data/kent.csv, validates schema compliance, and updates services.csv, geocache, and historical vehicle registries.

Each directory page gives the day and times ("When is it on"), the red/blue fortnightly rota the stop belongs to,
and the real visit dates ("Session Information"), so start and exceptions come from those dates. The page also links
a "mobile library service calendar" PDF on kent.gov.uk, which is behind a bot check and was not machine-readable.
"""

from _common import batch_lookup_postcodes, cached_reviewed_location
import os
import re
import ssl
import time
import json
import csv
import urllib.request
from collections import Counter
from datetime import date, datetime, timedelta
from bs4 import BeautifulSoup
from frictionless import Resource, Schema
from start_dates import start_issue

AUTHORITY_NAME = "Kent"
AUTHORITY_CODE = "E10000016"
SLUG = "kent"

BASE_URL = "https://local.kent.gov.uk/kb5/kent/directory"
LIST_URL = f"{BASE_URL}/results.page?communitychannel=8&nh=100&sr="
SERVICE_URL = f"{BASE_URL}/service.page?id="

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8'
}

# Disable SSL verification due to certificate chain issues on local.kent.gov.uk
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE






def fetch_url(url, retries=3, delay=0.5):
    """Fetch URL as UTF-8 HTML with linear backoff retries using the unverified SSL context.
    Returns decoded HTML or None if all retries fail."""
    req = urllib.request.Request(url, headers=HEADERS)
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, context=ctx, timeout=25) as resp:
                return resp.read().decode('utf-8', errors='ignore')
        except Exception as e:
            if attempt == retries - 1:
                print(f"Error fetching {url}: {e}")
                return None
            time.sleep(delay * (attempt + 1))
    return None


MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTH_RE = "|".join(MONTHS)
DATE_LEFT_RE = re.compile(r"(?:\d{1,2}(?:st|nd|rd|th)?|and|ad|[,&\s])+", re.I)
WHEN_RE = re.compile(r"(?:Alternate|Alternative|Every other)\s+([A-Za-z]+?)s?\s*:?\s+(.+?)\s*(?:\([^)]*\))?$", re.I)
TIME_RANGE_RE = re.compile(r"(\d{1,2})(?::(\d{2}))?\s*([ap]m)?\s*(?:to|-|–|and)\s*(\d{1,2})(?::(\d{2}))?\s*([ap]m)?", re.I)
CYCLE_DAYS = 14

# Source errors that cannot be detected from the page itself, keyed by directory service id
SERVICE_CORRECTIONS = {
    # Dates are all Wednesdays (the Wednesday red run has a free slot after Blue Bell Hill at 09:40); the page says
    # Thursday, when Hartlip is already at the same time on the Thursday red run.
    "eJzFCnn79aE": {"day": "Wednesday"},
    # The page's August/September dates fall in blue weeks while its label, its July dates and every other stop on
    # the Sturry red Tuesday run (1, 15 and 29 September) are red weeks, so the later dates are typos.
    "F8Bj104xxNU": {"drop_dates": ["2026-08-11", "2026-08-25", "2026-09-08", "2026-09-22"]},
    # Both lists say "13 and 17 January" (a Sunday); the other blue Wednesday stops visit on 13 and 27 January.
    "T1grveu4bBo": {"add_dates": ["2027-01-27"]},
    "W8f3wrqRyvM": {"add_dates": ["2027-01-27"]},
}


def clean_line(text):
    return re.sub(r"\s+", " ", text.replace("\xa0", " ")).strip()


def parse_date_line(line):
    """(month number, [day numbers]) for lines such as '3 & 17 November' or '2, 16 and 30 April', else None."""
    m = re.fullmatch(rf"(.*?)\s*({MONTH_RE})", line, re.IGNORECASE)
    if not m or not DATE_LEFT_RE.fullmatch(m.group(1)) or not re.search(r"\d", m.group(1)):
        return None
    return MONTHS.index(m.group(2).title()) + 1, [int(n) for n in re.findall(r"\d+", m.group(1))]


def resolve_dates(entries, weekday, ref_year, who):
    """Dates for year-less (month, days) entries listed in order: the year rolls over at each fall in month number.
    The starting year is whichever of ref_year-1..ref_year+1 puts most dates on `weekday`."""
    best = None
    for first_year in (ref_year - 1, ref_year, ref_year + 1):
        year, prev, found = first_year, 0, []
        try:
            for month, days in entries:
                if month < prev:
                    year += 1
                prev = month
                found.extend(date(year, month, d) for d in days)
        except ValueError:
            continue
        key = (sum(d.weekday() == weekday for d in found), -abs(first_year - ref_year))
        if best is None or key > best[0]:
            best = (key, found)
    if best is None or best[0][0] < len(best[1]) * 0.6:
        raise ValueError(f"{who}: listed dates do not fall on a {DAYS[weekday]}")
    return best[1]


def to_minutes(hour, minute, meridiem):
    h = int(hour)
    if meridiem == "pm" and h < 12:
        h += 12
    elif meridiem == "am" and h == 12:
        h = 0
    return h * 60 + int(minute or 0)


def parse_time_range(text, who):
    """(arrival, departure) as HH:MM from '11:15am to 12:10pm', fixing the council's am/pm slips
    (11:15am to 12:10am, 11:25am - 11:55pm)."""
    m = TIME_RANGE_RE.search(text)
    if not m:
        raise ValueError(f"{who}: cannot read times from {text!r}")
    h1, m1, a1, h2, m2, a2 = m.groups()
    a1, a2 = (a1 or a2 or "").lower(), (a2 or a1 or "").lower()
    if not a1:
        raise ValueError(f"{who}: no am/pm in {text!r}")
    start, end = to_minutes(h1, m1, a1), to_minutes(h2, m2, a2)
    if end <= start and a2 == "am":
        end += 12 * 60
    elif end - start > 4 * 60 and a2 == "pm":
        end -= 12 * 60
    if not 7 * 60 <= start < end <= 20 * 60 or end - start > 4 * 60:
        raise ValueError(f"{who}: implausible times {text!r}")
    return f"{start // 60:02d}:{start % 60:02d}", f"{end // 60:02d}:{end % 60:02d}"


def parse_service_page(html, sid, ref_year):
    """Read one directory page. The "When is it on" line gives the day and times, "Session Information" and the
    opening sentence give the visit dates (both are used because each has typos the other lacks)."""
    soup = BeautifulSoup(html, "html.parser")
    h1 = clean_line(soup.find("h1").get_text(" ")) if soup.find("h1") else ""
    who = f"{sid} ({h1})"
    m_h1 = re.match(r"^(.*?)\s*-\s*mobile library stop[\s*-]*\((.*?)\)\s*$", h1, re.IGNORECASE)
    if not m_h1:
        raise ValueError(f"{who}: unexpected page title")
    name, vehicle = m_h1.group(1).strip(), m_h1.group(2).strip()
    community, stop_name = [x.strip() for x in name.split(",", 1)] if "," in name else (name, name)

    main_elem = soup.find(id="page-content-main")
    if main_elem is None:
        raise ValueError(f"{who}: no page content")
    lines = [clean_line(t) for t in main_elem.get_text("\n", strip=True).split("\n") if clean_line(t)]
    main_text = "\n".join(lines)

    # Postcode and address (location fields, kept as before)
    postcode = ""
    pc_match = re.search(r"Postcode\s+([A-Z]{1,2}[0-9][0-9A-Z]?\s*[0-9][A-Z]{2})", main_text, re.IGNORECASE)
    if pc_match:
        postcode = pc_match.group(1).strip().upper()
    addr_match = re.search(r"Address\s*\n(.*?)(?=\nPostcode|\nView|\nGet directions)", main_text, re.DOTALL)
    if addr_match:
        address = ", ".join(l.strip() for l in addr_match.group(1).strip().split("\n") if l.strip())
    else:
        address = f"{stop_name}, {community}" if community != stop_name else stop_name

    if "When is it on" not in lines:
        raise ValueError(f"{who}: no 'When is it on' line")
    when = lines[lines.index("When is it on") + 1]
    m_when = WHEN_RE.match(when)
    if not m_when or m_when.group(1).title() not in DAYS:
        raise ValueError(f"{who}: cannot read day from {when!r}")
    day = m_when.group(1).title()
    arrival, departure = parse_time_range(m_when.group(2), who)

    correction = SERVICE_CORRECTIONS.get(sid, {})
    day = correction.get("day", day)
    weekday = DAYS.index(day)

    # Colour of the fortnightly rota (the page says "red route stop" or "red session stop")
    m_col = re.search(r"This is an? (red|blue) (?:route|session) stop", main_text.replace("\n", " "), re.IGNORECASE)
    if not m_col:
        raise ValueError(f"{who}: no red/blue route in the notes")
    colour = m_col.group(1).title()

    # Visit dates: the opening sentence's lines and the Session Information list
    if "Who to contact" not in lines or "Session Information" not in lines:
        raise ValueError(f"{who}: no date sections")
    lead_entries = [e for e in (parse_date_line(l) for l in lines[1:lines.index("Who to contact")]) if e]
    session_entries = []
    for l in lines[lines.index("Session Information") + 1:]:
        entry = parse_date_line(l)
        if not entry:
            break
        session_entries.append(entry)
    dates = set()
    for entries in (lead_entries, session_entries):
        if entries:
            found = resolve_dates(entries, weekday, ref_year, who)
            # A date on the wrong weekday is a typo in that list (13 & 17 November); the other list has it right
            dates.update(d for d in found if d.weekday() == weekday)
    dates -= {date.fromisoformat(d) for d in correction.get("drop_dates", [])}
    dates |= {date.fromisoformat(d) for d in correction.get("add_dates", [])}
    if not dates:
        raise ValueError(f"{who}: no visit dates")
    dates = sorted(dates)
    if any((b - a).days % CYCLE_DAYS for a, b in zip(dates, dates[1:])):
        raise ValueError(f"{who}: dates are not a multiple of two weeks apart: {[d.isoformat() for d in dates]}")
    listed = set(dates)
    skipped = [dates[0] + timedelta(days=n) for n in range(CYCLE_DAYS, (dates[-1] - dates[0]).days, CYCLE_DAYS)
               if dates[0] + timedelta(days=n) not in listed]

    stop_type = "Private" if "school" in stop_name.lower() or "nursery" in stop_name.lower() else "Public"
    return {
        "id": sid, "community": community, "stop": stop_name, "address": address, "postcode": postcode,
        "day": day, "start": arrival, "end": departure, "frequency": 2, "vehicle": vehicle,
        "route": f"{vehicle} {colour} Route - {day}", "colour": colour, "type": stop_type,
        "first_date": dates[0].isoformat(), "exceptions": ",".join(d.isoformat() for d in skipped),
        "url": f"{SERVICE_URL}{sid}&communitychannel=8",
    }


FIELDS = [
    ("local_authority", "Local authority"), ("local_authority_code", "Local authority code"),
    ("mobile_name", "Mobile name"), ("route", "Route"), ("community", "Community"), ("stop", "Stop"),
    ("address", "Address"), ("postcode", "Postcode"), ("geox", "GeoX"), ("geoy", "GeoY"), ("day", "Day"),
    ("type", "Type"), ("arrival", "Arrival"), ("departure", "Departure"), ("frequency", "Frequency"),
    ("start", "Start"), ("end", "End"), ("exceptions", "Exceptions"), ("timetable", "Timetable"),
]


def build_records(parsed_records, geocache):
    """Schema rows, sorted by mobile, route and arrival. Start is the earliest visit date the page lists."""
    stops_records = []
    for rec in parsed_records:
        pc = rec["postcode"]
        norm_pc = pc.replace(" ", "").upper() if pc else ""
        coords = geocache.get(pc) or geocache.get(norm_pc)
        lat = round(coords[0], 6) if coords and coords[0] else ""
        lng = round(coords[1], 6) if coords and coords[1] else ""
        reference = cached_reviewed_location(geocache, AUTHORITY_NAME, rec["community"], rec["stop"])
        if reference and (reference["source"] == "council_gis" or not (lat and lng)):
            lat, lng = reference["geoy"], reference["geox"]
        frequency = f"FREQ=WEEKLY;INTERVAL={rec['frequency']}"
        row = {
            "Local authority": AUTHORITY_NAME,
            "Local authority code": AUTHORITY_CODE,
            "Mobile name": rec["vehicle"],
            "Route": rec["route"],
            "Community": rec["community"],
            "Stop": rec["stop"],
            "Address": rec["address"],
            "Postcode": pc,
            "GeoX": lng,
            "GeoY": lat,
            "Day": rec["day"],
            "Type": rec["type"],
            "Arrival": rec["start"],
            "Departure": rec["end"],
            "Frequency": frequency,
            "Start": rec["first_date"],
            "End": "",
            "Exceptions": rec["exceptions"],
            "Timetable": rec["url"],
        }
        issue = start_issue({"start": row["Start"], "day": row["Day"], "frequency": frequency})
        if issue:
            raise ValueError(f"{rec['id']}: {issue}")
        stops_records.append(row)
    # Same order as ever: by mobile, then route colour (the day suffix is ignored), then arrival
    stops_records.sort(key=lambda r: (r["Mobile name"], re.sub(r" - \w+day$", "", r["Route"]), r["Arrival"], r["Community"], r["Stop"]))
    return stops_records


def write_csv(path, records):
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow([column for column, _ in FIELDS])
        for row in records:
            writer.writerow([row[key] for _, key in FIELDS])


def warn_colour_mismatches(parsed_records):
    """The red and blue rotas alternate weeks, so a stop's first date should fall in the weeks its colour implies.
    Report stops whose dates disagree with their colour (the page is kept as published)."""
    def parity(rec):
        first = date.fromisoformat(rec["first_date"])
        return ((first - timedelta(days=first.weekday())).toordinal() // 7) % 2
    votes = {}
    for rec in parsed_records:
        votes.setdefault(rec["colour"], Counter())[parity(rec)] += 1
    usual = {colour: counts.most_common(1)[0][0] for colour, counts in votes.items()}
    for rec in parsed_records:
        if parity(rec) != usual[rec["colour"]]:
            print(f"[{SLUG}] Warning: {rec['id']} {rec['community']}, {rec['stop']} is a {rec['colour']} route stop "
                  f"but its dates ({rec['first_date']}...) fall in the other colour's weeks")


def run():
    """Discover Kent directory pages, extract stops, geocode postcodes, write data/kent.csv,
    validate against the schema, and update geocache, vehicle history, and services.csv."""
    print(f"[{SLUG}] Starting discovery and harvest for {AUTHORITY_NAME} ({AUTHORITY_CODE})...")
    timestamp = datetime.utcnow().strftime("%Y-%m-%d")
    ref_year = int(timestamp[:4])
    raw_dir = os.path.join("raw", SLUG, timestamp)
    os.makedirs(raw_dir, exist_ok=True)
    raw_services_dir = os.path.join(raw_dir, "services")
    os.makedirs(raw_services_dir, exist_ok=True)

    # Load persistent geocache
    geocache_path = os.path.join("geocache", "stops_reference.json")
    if os.path.exists(geocache_path):
        with open(geocache_path, "r", encoding="utf-8") as f:
            geocache = json.load(f)
    else:
        geocache = {}

    # Step 1: Discover all service IDs
    sr = 0
    service_ids = []
    while True:
        url = f"{LIST_URL}{sr}"
        print(f"[{SLUG}] Fetching directory results page sr={sr}...")
        raw_list_file = os.path.join(raw_dir, f"results_sr_{sr}.html")
        if os.path.exists(raw_list_file):
            with open(raw_list_file, "r", encoding="utf-8") as f:
                html = f.read()
        else:
            html = fetch_url(url)
            if not html:
                break
            with open(raw_list_file, "w", encoding="utf-8") as f:
                f.write(html)

        matches = re.findall(r'href=[\'"](?:/kb5/kent/directory/)?service\.page\?id=([^\'&"]+)', html)
        if not matches:
            break
        
        new_ids = [m for m in matches if m not in service_ids]
        if not new_ids:
            break
        
        service_ids.extend(new_ids)
        print(f"[{SLUG}] Found {len(new_ids)} new services (total collected: {len(service_ids)})")
        
        # LIST_URL requests nh=100 results per page; fewer indicates the final page
        if len(new_ids) < 100:
            break
        
        sr += 100
        time.sleep(0.3)

    print(f"[{SLUG}] Total Kent service pages to process: {len(service_ids)}")

    # Step 2: Fetch and parse each service page
    parsed_records = []
    postcodes_to_lookup = set()
    vehicles_seen = set()

    for idx, sid in enumerate(service_ids):
        raw_path = os.path.join(raw_services_dir, f"{sid}.html")
        if os.path.exists(raw_path):
            with open(raw_path, "r", encoding="utf-8") as f:
                html = f.read()
        else:
            time.sleep(0.12)
            surl = f"{SERVICE_URL}{sid}&communitychannel=8"
            html = fetch_url(surl)
            if not html:
                continue
            with open(raw_path, "w", encoding="utf-8") as f:
                f.write(html)
        
        rec = parse_service_page(html, sid, ref_year)
        vehicles_seen.add(rec["vehicle"])
        parsed_records.append(rec)

        if rec["postcode"]:
            postcodes_to_lookup.add(rec["postcode"])

        if (idx + 1) % 50 == 0:
            print(f"[{SLUG}] Processed {idx + 1}/{len(service_ids)} stops...")

    print(f"[{SLUG}] Parsed {len(parsed_records)} stops. Geocoding {len(postcodes_to_lookup)} unique postcodes...")

    # Step 3: Batch geocoding
    needed_pcs = [pc for pc in postcodes_to_lookup if pc not in geocache]
    print(f"[{SLUG}] {len(needed_pcs)} postcodes to resolve via api.postcodes.io...")

    if needed_pcs:
        resolved = batch_lookup_postcodes(needed_pcs)
        for pc, coords in resolved.items():
            geocache[pc] = coords
            norm_pc = pc.replace(" ", "").upper()
            geocache[norm_pc] = coords
        print(f"[{SLUG}] Successfully resolved {len(resolved)} postcodes.")

        # Persist geocache
        with open(geocache_path, "w", encoding="utf-8") as f:
            json.dump(geocache, f, indent=2)

    # Step 4: Assemble schema-compliant dataset
    stops_records = build_records(parsed_records, geocache)
    warn_colour_mismatches(parsed_records)

    out_csv = os.path.join("data", f"{SLUG}.csv")
    write_csv(out_csv, stops_records)

    print(f"[{SLUG}] Successfully written {len(stops_records)} stops to {out_csv}")

    # Step 5: Frictionless schema validation
    print(f"[{SLUG}] Running Frictionless schema validation...")
    schema = Schema("schemas/mobile-library-stops.json")
    schema.foreign_keys = []
    resource = Resource(out_csv, schema=schema)
    report = resource.validate()
    print(f"[{SLUG}] Validation result: valid={report.valid}, errors={len(report.flatten(['rowNumber', 'fieldNumber', 'code', 'message']))}")
    if not report.valid:
        for err in report.flatten(['rowNumber', 'fieldNumber', 'code', 'message'])[:10]:
            print(f"  Row {err[0]}, Field {err[1]}: [{err[2]}] {err[3]}")
    else:
        print(f"[{SLUG}] 0 schema errors! Validation successful.")

    # Step 6: Update historical vehicle registry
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
                    "Notes": "Extracted from Kent County Council directory service pages"
                })
                added += 1

        if added > 0:
            with open(vehicles_csv, "w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=v_fieldnames)
                writer.writeheader()
                writer.writerows(existing_rows)
            print(f"[{SLUG}] Added {added} vehicles to historical vehicle registry.")

    # Step 7: Update services.csv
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
                r["format"] = "HTML Directory"
                r["source_url"] = "https://local.kent.gov.uk/kb5/kent/directory/results.page?communitychannel=8"
                r["notes"] = f"Harvested {len(stops_records)} stops across Ashford, Dover, Maidstone, Northfleet, Sturry mobile libraries."
                updated = True
                break

        if updated:
            with open(services_csv, "w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=s_fieldnames)
                writer.writeheader()
                writer.writerows(rows)
            print(f"[{SLUG}] Updated services.csv record for Kent.")


if __name__ == "__main__":
    run()
