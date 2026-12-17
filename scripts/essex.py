"""
Ingestion script for Essex County Council Mobile Library Service.

Two sources per district on libraries.essex.gov.uk/digital-content/our-mobile-and-home-library-services/mobile-libraries/:
  * the district web page: one card per stop with its van, time and the real visit dates
    (2026 and 2027). This is the current timetable and supplies van, day, times, start and exceptions.
  * the embedded Google My Maps KML feed: stop names and map pins (the pins' coordinates are the
    location source). Its day/time/van text is out of date for several stops and is not used.
Every web page card must match a KML placemark; KML placemarks missing from the page are no longer
on the timetable and are left out.
Validates schema compliance and updates services.csv, geocache, and historical vehicle registries.
"""

from _common import reverse_geocode_postcode, save_raw
import os
import re
import csv
import json
from datetime import date, datetime, timedelta
import urllib.request
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup
from frictionless import Resource, Schema

DATASET_SLUG = "essex"
AUTHORITY_NAME = "Essex"
GSS_CODE = "E10000012"
BASE_URL = "https://libraries.essex.gov.uk/digital-content/our-mobile-and-home-library-services/mobile-libraries/"

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) LibrariesHacked/MobileLibrariesMonitor"}

DISTRICT_MAPS = {
    "basildon": "1x4NzRu4tawPK52mW0RknyAslNZssrkLc",
    "braintree": "1gjmvui2K-YmXF-nHrAzgVvsCA67LRjH-",
    "brentwood": "15vxabtcyRPg3s-WiHd4F__s8a9Si7G84",
    "castle_point": "1-yU2nTd8G3O2OO4cVjXBzQilj9NB7y6o",
    "chelmsford": "1iSmdbkIhGsD5KnXfN13xlc7rTTugQrQd",
    "colchester": "1hRIM87MjPEL6f708FAD4a1U8EwPf7fbC",
    "epping_forest": "1Op4ZNsP1idEEOQFTZqMcJAradKQySjMB",
    "harlow": "1uVQl4J0ef7a23h5c5Int0xbq3V3bZMS2",
    "maldon": "1U6I5tu73zdmTrQIiy7n7ixRBLeR6jBW8",
    "rochford": "1USd0XuJQTl4UoZGhCda_stpvjQF6Dk3g",
    "tendring": "1_K5ufreVPkmVRS0N72p6hnkn2vrWEzFZ",
    "uttlesford": "1kpUvEYAcf6RV1JQPFKGTgWT03YbYFq07"
}

KML_NS = {"kml": "http://www.opengis.net/kml/2.2"}

FREQUENCY = "FREQ=WEEKLY;INTERVAL=3"
CYCLE_DAYS = 21
DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

# District page card name -> KML placemark name, where the council's page and map spell a stop differently.
# Every entry was checked against van, time slot and neighbouring stops; spelling/punctuation-only
# differences are handled by norm_name() and need no entry.
CARD_TO_KML_NAME = {
    ("braintree", "Cressing, Springett Place"): "Cressing, Springett House",
    ("braintree", "Rayne, Rayne School"): "Rayne, Primary School",
    ("braintree", "Great Saling, Grove Villas"): "Great Sailing, Grove Villas",
    ("braintree", "Ridgewell, Church Lane (School)"): "Ridgewell, Church Lane",
    ("braintree", "Bocking, Polly's Field Village"): "Polly's Field Village, Bocking",
    ("braintree", "Mount Bures, Craigs Lane/Hall Road"): "Mount Bures, Craig's Lane and Hall Road",
    ("braintree", "Wickham St Paul, Village Green"): "Wickham St Paul, The Village Green",
    ("brentwood", "West Horndon , Fyield Close"): "West Horndon, Fyfield Close",
    ("castle_point", "Canvey, Kings Caravan Park"): "Canvey Island, Kings Caravan Park",
    ("chelmsford", "East Hanningfield, The Folly Bistro/Pub"): "East Hanningfield, The Folly Bistro",
    ("colchester", "Wivenhoe, Colchester University of Essex"): "Valley Car Park, University of Essex",
    ("colchester", "Mile End, Mill Road (Opp Myland Primary School)"): "Mylands Primary School, Mill Road",
    ("colchester", "West Bergholt, Lexden Road by Scout Hut"): "West Bergholt, Lexden Road (Scout Hut)",
    ("colchester", "Colchester, St John Church"): "Colchester, St John's Church",
    ("colchester", "Colchester, Highwoods Community Centre"): "Highwoods, Community Centre",
    ("colchester", "Langenhoe, Bracken Way"): "Bracken Way, Langenhoe",
    ("colchester", "Peldon, The Glebe"): "Peldon, Little Doves Day Nursery",
    ("colchester", "Abberton, Langenhoe School"): "Langenhoe School, Abberton",
    ("colchester", "Copford, Orchard Road"): "Copford, Orchard Close",
    ("colchester", "Chappel, Swan Grove"): "Chapple, Swan Grove",
    ("epping_forest", "Stanford Rivers, Hop Gardens (Caravan Site)"): "Stanford Rivers, Hop Gardens",
    ("epping_forest", "Lower Sheering, Old Post Office Sheering Lower Road"): "Lower Sheering Road, Old Post Office",
    ("epping_forest", "Fyfield, Primary School, Queen Street"): "Fyfield, Queen Street",
    ("epping_forest", "Epping Green, The Green"): "The Green, Epping Green",
    ("epping_forest", "Dobbs Weir, Village Hall Car Park"): "Dobbs Weir Road, Village Hall Carpark",
    ("epping_forest", "The Village Hall, Matching Tye"): "Matching Tye, Village Hall",
    ("harlow", "Harlow, Busy Bees Nursery"): "Harlow, Busy Bees Preschool",
    ("maldon", "St. Lawrence Bay, Village Hall"): "St Lawrence Bay, Village Hall Diddycots Preschool",
    ("maldon", "Maylandsea, The Drive (School Bus Layby)"): "Maylandsea, School Bus Layby",
    ("maldon", "Purleigh, Snows Corner"): "Purleigh Snows, Corner Outside Shop",
    ("maldon", "Althorne, Village Hall, Summerhill"): "Althorne, Summerhill Village Hall",
    ("rochford", "Pagelsham, The Plough and Sail, East End"): "Paglesham East End, The Plough & Snail",
    ("tendring", "Ardleigh, The Layby, St Mary's Church"): "Ardleigh, St Mary's Church",
    ("tendring", "Thorpe-le-Soken, Thorpe Sports & Social Club"): "Thorpe Le Soken, Sports & Social Club",
    ("tendring", "Ramsey, Castle Inn"): "Ramsey Village, Castle Inn",
    ("uttlesford", "Leaden Roding, Rodings Primary School"): "Leaden Roding Primary School",
    ("uttlesford", "Clavering, Christian Centre"): "Clements Close, Clavering",
    ("uttlesford", "Great Sampford, Red Lion"): "Great Sampford, The Red Lion",
    ("uttlesford", "Radwinter, Primary School, Water Lane"): "Radwinter, Primary School",
    ("uttlesford", "Langley Upper Green, Long Ley"): "Long Ley, Langley Upper Green",
}

# Source errors: a stop whose card has the wrong dates takes the dates of a neighbour on the same run.
# White Notley's card lists 14-Dec-26 (a Monday, like the rest of the Braintree Monday run and the map) and then only
# Wednesdays, so it takes Faulkbourne's Monday dates (which start on the same 14-Dec-26).
# Little Easton's card repeats the dates of the Wednesday Braintree run (02-Dec-26, 23-Dec-26, ...), which would put
# mobile library 1 in two places 18 miles apart at the same time. The map (Friday 12:00-12:30) and the slot straight
# after Lindsell put it at the end of the Friday Felsted-Stebbing-Lindsell run, so it takes Lindsell's dates.
# Medium confidence: those dates are inferred from the run, they are not printed against the stop.
DATES_FROM_CARD = {
    ("braintree", "White Notley, Vicarage Avenue"): "Faulkbourne, Village Hall",
    ("uttlesford", "Little Easton, Butchers Pasture"): "Lindsell, Old School House",
}

LABEL_RE = re.compile(r"(Postcode|Time|Route|\d{4} Dates)$")
DATE_RE = re.compile(r"(\d{1,2})\s*-\s*([A-Za-z]{3})(?:-(\d{2}))?")
TIME_RE = re.compile(r"(\d{1,2})(?:[.:](\d{2}))?\s*(am|pm|noon)?")

FIELDS = [
    ("local_authority", "Local authority"), ("local_authority_code", "Local authority code"),
    ("mobile_name", "Mobile name"), ("route", "Route"), ("community", "Community"), ("stop", "Stop"),
    ("address", "Address"), ("postcode", "Postcode"), ("geox", "GeoX"), ("geoy", "GeoY"), ("day", "Day"),
    ("type", "Type"), ("arrival", "Arrival"), ("departure", "Departure"), ("frequency", "Frequency"),
    ("start", "Start"), ("end", "End"), ("exceptions", "Exceptions"), ("timetable", "Timetable"),
]


def clean_text(text):
    return re.sub(r"\s+", " ", text).strip()


def norm_name(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


def parse_kml(kml_bytes, district):
    """Placemarks (name, coordinates) of one district's My Maps KML feed, in feed order."""
    root = ET.fromstring(kml_bytes)
    placemarks = []
    for p in root.findall(".//kml:Placemark", KML_NS):
        name_el = p.find("kml:name", KML_NS)
        coords_el = p.find(".//kml:coordinates", KML_NS)
        placemarks.append({
            "district": district,
            "name": name_el.text.strip() if name_el is not None and name_el.text else "",
            "coordinates": coords_el.text.strip() if coords_el is not None and coords_el.text else "",
        })
    return placemarks


def parse_district_page(html, district):
    """Stop cards (name, postcode, time text, date blocks, van) from a district web page."""
    main = BeautifulSoup(html, "html.parser").find("main")
    if main is None:
        raise ValueError(f"{district}: no <main> element in the district page")
    cards = []
    card = None
    for el in main.find_all(["h2", "h3", "p"]):
        text = clean_text(el.get_text(" "))
        if not text:
            continue
        if el.name == "h2":
            # The "Stop names" list at the top of the page is older than the cards, so it is ignored
            card = None if text == "Stop names" else {"district": district, "name": text, "tokens": []}
            if card is not None:
                cards.append(card)
        elif card is not None:
            card["tokens"].append(text)
    return [read_card(c) for c in cards]


def read_card(card):
    fields = {"date_blocks": []}
    tokens = card["tokens"]
    for i, token in enumerate(tokens):
        if not LABEL_RE.match(token):
            continue
        nxt = tokens[i + 1] if i + 1 < len(tokens) else ""
        value = "" if LABEL_RE.match(nxt) else nxt
        if token.endswith("Dates"):
            fields["date_blocks"].append((int(token[:4]), value))
        else:
            fields[token.lower()] = value
    who = f"{card['district']}: {card['name']}"
    for key in ("postcode", "time", "route"):
        if not fields.get(key):
            raise ValueError(f"{who}: card has no {key}")
    van = re.fullmatch(r"Mobile Library (\d+)", fields["route"])
    if not van:
        raise ValueError(f"{who}: unexpected route text {fields['route']!r}")
    return {
        "district": card["district"], "name": card["name"], "postcode": fields["postcode"],
        "time": fields["time"], "date_blocks": fields["date_blocks"], "van": fields["route"],
    }


def parse_visit_dates(date_blocks, who):
    """Every date listed on a card. The block heading gives the year unless the date carries one (14-Dec-26)."""
    found = set()
    for year, text in date_blocks:
        if re.sub(r"[\s,]", "", DATE_RE.sub("", text)):
            raise ValueError(f"{who}: unparsed text in dates {text!r}")
        for m in DATE_RE.finditer(text):
            y = 2000 + int(m.group(3)) if m.group(3) else year
            try:
                found.add(datetime.strptime(f"{m.group(1)} {m.group(2)} {y}", "%d %b %Y").date())
            except ValueError:
                raise ValueError(f"{who}: bad date {m.group(0)!r} in {text!r}")
    if not found:
        raise ValueError(f"{who}: no visit dates")
    return sorted(found)


def visit_schedule(dates, district, name):
    """(day, start, exceptions) from a card's visit dates: start is the earliest listed date and
    exceptions are the dates in the three-weekly sequence that the card skips (e.g. bank holidays)."""
    who = f"{district}: {name}"
    if len({d.weekday() for d in dates}) != 1:
        raise ValueError(f"{who}: dates fall on different weekdays: {[d.isoformat() for d in dates]}")
    start = dates[0]
    if any((d - start).days % CYCLE_DAYS for d in dates):
        raise ValueError(f"{who}: dates are not three weeks apart: {[d.isoformat() for d in dates]}")
    listed = set(dates)
    skipped = [start + timedelta(days=n) for n in range(CYCLE_DAYS, (dates[-1] - start).days, CYCLE_DAYS)
               if start + timedelta(days=n) not in listed]
    return DAY_NAMES[start.weekday()], start, skipped


def parse_card_time(text, who):
    """('HH:MM', 'HH:MM') from card times such as '9.50am to 10.20am', '12noon to 12.30pm' or '1.25 to 1.55pm'."""
    found = TIME_RE.findall(text.lower().replace("12noon", "12 noon"))
    if len(found) != 2:
        raise ValueError(f"{who}: cannot read times from {text!r}")
    minutes = []
    for hour, minute, meridiem in found:
        h = int(hour)
        if meridiem == "noon":
            meridiem = "pm"
        minutes.append([h, int(minute or 0), meridiem])
    if not minutes[0][2]:
        minutes[0][2] = minutes[1][2]
    values = []
    for h, m, meridiem in minutes:
        if meridiem == "pm" and h < 12:
            h += 12
        elif meridiem == "am" and h == 12:
            h = 0
        values.append(h * 60 + m)
    # The council sometimes writes "am" for the end time of a stop that runs past midday (11.45am - 12.15am)
    if values[1] <= values[0] and minutes[1][2] == "am":
        values[1] += 12 * 60
    if not 6 * 60 <= values[0] < values[1] <= 20 * 60:
        raise ValueError(f"{who}: implausible times {text!r}")
    return tuple(f"{v // 60:02d}:{v % 60:02d}" for v in values)


def match_cards(placemarks, cards):
    """Map each card to its KML placemark; returns {id(placemark): card}."""
    by_name = {}
    for pm in placemarks:
        key = (pm["district"], norm_name(pm["name"]))
        if key in by_name:
            raise ValueError(f"{pm['district']}: two KML placemarks named {pm['name']!r}")
        by_name[key] = pm
    matched = {}
    for card in cards:
        kml_name = CARD_TO_KML_NAME.get((card["district"], card["name"]), card["name"])
        pm = by_name.get((card["district"], norm_name(kml_name)))
        if pm is None:
            raise ValueError(f"{card['district']}: no KML placemark for page stop {card['name']!r}")
        if id(pm) in matched:
            raise ValueError(f"{card['district']}: two page stops match KML placemark {pm['name']!r}")
        matched[id(pm)] = card
    return matched


def build_records(placemarks, cards, postcode_lookup):
    """Stop records in KML order. Names and pins come from the KML, everything about the visits from the page."""
    matched = match_cards(placemarks, cards)
    records = []
    for p in placemarks:
        card = matched.get(id(p))
        if card is None:
            print(f"[{DATASET_SLUG}] Not on the {p['district']} timetable page, left out: {p['name']}")
            continue
        who = f"{card['district']}: {card['name']}"
        name_raw = p["name"]

        lng, lat = None, None
        parts = [c.strip() for c in p["coordinates"].split(",")]
        if len(parts) >= 2:
            try:
                lng, lat = float(parts[0]), float(parts[1])
            except ValueError:
                pass

        # Split Name into Community and Stop
        if "," in name_raw:
            comm, stop = [x.strip() for x in name_raw.split(",", 1)]
        elif "–" in name_raw:
            comm, stop = [x.strip() for x in name_raw.split("–", 1)]
        elif "-" in name_raw:
            comm, stop = [x.strip() for x in name_raw.split("-", 1)]
        else:
            comm = stop = name_raw

        van = card["van"]
        date_blocks = card["date_blocks"]
        donor = DATES_FROM_CARD.get((card["district"], card["name"]))
        if donor:
            date_blocks = next(c["date_blocks"] for c in cards if (c["district"], c["name"]) == (card["district"], donor))
        day, start, skipped = visit_schedule(parse_visit_dates(date_blocks, who), card["district"], card["name"])
        arr, dep = parse_card_time(card["time"], who)
        postcode = postcode_lookup(lat, lng) if lat and lng else ""
        route_name = f"{van} {card['district'].replace('_', ' ').title()} {day}"

        # Schools and nurseries are not open to everyone; the schema only allows Public or Private here
        stop_type = "Private" if "school" in stop.lower() or "nursery" in stop.lower() else "Public"

        records.append({
            "Local authority": AUTHORITY_NAME,
            "Local authority code": GSS_CODE,
            "Mobile name": van,
            "Route": route_name,
            "Community": comm,
            "Stop": stop,
            "Address": f"{stop}, {comm}" if stop != comm else comm,
            "Postcode": postcode,
            "GeoX": round(lng, 6) if lng is not None else "",
            "GeoY": round(lat, 6) if lat is not None else "",
            "Day": day,
            "Type": stop_type,
            "Arrival": arr,
            "Departure": dep,
            "Frequency": FREQUENCY,
            "Start": start.isoformat(),
            "End": "",
            "Exceptions": ",".join(d.isoformat() for d in skipped),
            "Timetable": f"{BASE_URL}{card['district'].replace('_', '-')}",
        })
    # A route whose stops fall in different weeks of the three-week rota is really separate trips; name the week
    by_route = {}
    for rec in records:
        phase = date.fromisoformat(rec["Start"]).toordinal() % CYCLE_DAYS
        by_route.setdefault(rec["Route"], {}).setdefault(phase, []).append(rec)
    for route, phases in by_route.items():
        if len(phases) > 1:
            for group in phases.values():
                first = min(date.fromisoformat(r["Start"]) for r in group)
                monday = first - timedelta(days=first.weekday())
                for r in group:
                    r["Route"] = f"{route} (week of {monday.day} {monday.strftime('%b %Y')})"
    return records


def write_csv(path, records):
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow([column for column, _ in FIELDS])
        for rec in records:
            writer.writerow([rec[key] for _, key in FIELDS])


def main():
    """Download Essex district KML feeds, geocode and validate stops, and write data/essex.csv and metadata registries."""
    date_stamp = datetime.now().strftime("%Y-%m-%d")
    raw_dir = os.path.join("raw", DATASET_SLUG, date_stamp)
    os.makedirs(raw_dir, exist_ok=True)

    # Load existing geocache
    geocache_path = os.path.join("geocache", "stops_reference.json")
    if os.path.exists(geocache_path):
        with open(geocache_path, "r", encoding="utf-8") as f:
            geocache = json.load(f)
    else:
        geocache = {}

    postcode_cache = {}
    placemarks = []
    cards = []

    for district, mid in DISTRICT_MAPS.items():
        kml_url = f"https://www.google.com/maps/d/kml?mid={mid}&forcekml=1"
        dest_file = os.path.join(raw_dir, f"{district}.kml")
        print(f"[{DATASET_SLUG}] Downloading {district} KML feed and timetable page...")

        if os.path.exists(dest_file):
            with open(dest_file, "rb") as f:
                kml_bytes = f.read()
        else:
            req = urllib.request.Request(kml_url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=15) as resp:
                kml_bytes = resp.read()
            with open(dest_file, "wb") as f:
                f.write(kml_bytes)

        district_pms = parse_kml(kml_bytes, district)
        page_html = save_raw(raw_dir, f"{district}.html", f"{BASE_URL}{district.replace('_', '-')}")
        district_cards = parse_district_page(page_html, district)
        print(f"[{DATASET_SLUG}] {district}: {len(district_pms)} KML placemarks, {len(district_cards)} timetable stops")
        placemarks.extend(district_pms)
        cards.extend(district_cards)

    print(f"[{DATASET_SLUG}] Total placemarks across Essex: {len(placemarks)}, timetable stops: {len(cards)}")

    stops_records = build_records(placemarks, cards, lambda lat, lng: reverse_geocode_postcode(lat, lng, postcode_cache))

    print(f"[{DATASET_SLUG}] Prepared {len(stops_records)} validated stop records.")

    # Write output CSV
    output_path = os.path.join("data", f"{DATASET_SLUG}.csv")
    write_csv(output_path, stops_records)

    print(f"[{DATASET_SLUG}] Saved dataset to {output_path}")

    # Frictionless validation
    print(f"[{DATASET_SLUG}] Validating schema compliance...")
    schema = Schema("schemas/mobile-library-stops.json")
    # Clear foreign keys so the standalone CSV validates without external lookup tables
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
            # Strip non-alphanumeric characters to build normalized geocache keys
            norm_c = re.sub(r"[^a-z0-9]", "", s["Community"].lower())
            norm_st = re.sub(r"[^a-z0-9]", "", s["Stop"].lower())
            k1 = f"{DATASET_SLUG}::{norm_c}::{norm_st}"
            if k1 not in geocache:
                geocache[k1] = {
                    "authority": AUTHORITY_NAME,
                    "community": s["Community"],
                    "stop": s["Stop"],
                    "address": s["Address"],
                    "postcode": s["Postcode"],
                    "geox": float(s["GeoX"]),
                    "geoy": float(s["GeoY"]),
                    "source": f"{DATASET_SLUG}.csv"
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
                    row["source_url"] = BASE_URL
                    row["source_format"] = "Google My Maps / KML"
                    row["last_checked"] = date_stamp
                    row["last_updated"] = date_stamp
                    row["notes"] = f"Harvested {len(stops_records)} stops across all 12 districts from official Essex County Council Google My Maps feeds."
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
        for van_n in ["Mobile Library 1", "Mobile Library 2"]:
            if van_n not in existing:
                v_rows.append({
                    "Local authority": AUTHORITY_NAME,
                    "Mobile name": van_n,
                    "Dataset slug": DATASET_SLUG,
                    "Status": "Active",
                    "Notes": "Essex County Council three-weekly rural mobile fleet vehicle."
                })
        with open(v_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=v_fn)
            writer.writeheader()
            writer.writerows(v_rows)
        print(f"[{DATASET_SLUG}] Updated {v_path}")


if __name__ == "__main__":
    main()
