"""Manual Geocoding and Coordinate Verification Tool.

Records explicitly reviewed, stop-specific coordinate overrides in geocache/manual_pins.json.

Usage:
  python scripts/manual_geocode.py --export-queue
  python scripts/manual_geocode.py --import-queue data/geocoding_review_queue.csv
  python scripts/manual_geocode.py --update --authority conwy --community "Example" --stop "Village Hall" --lat 53.02340 --lon -3.56120 --reviewed-by "Reviewer" --source-reference "https://example.org/map" --notes "Checked against council stop map"
  python scripts/manual_geocode.py --apply-overrides
  python scripts/manual_geocode.py --review [--limit 10]
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import sys
import tempfile
import urllib.parse
from pathlib import Path
from datetime import date
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import describe_frequency
from combine import determine_accuracy
from location_overrides import load_overrides, stop_key, validate_override

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
GEOCACHE_DIR = ROOT / "geocache"
MANUAL_PINS_FILE = GEOCACHE_DIR / "manual_pins.json"
BBOX_FILE = GEOCACHE_DIR / "authority_bboxes.json"
STOPS_REF_FILE = GEOCACHE_DIR / "stops_reference.json"


def normalise_key(text: str) -> str:
    """Lowercase text and strip non-alphanumeric characters."""
    if not text:
        return ""
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


def load_manual_pins() -> dict[str, Any]:
    """Load manually verified pins from geocache/manual_pins.json."""
    return load_overrides(MANUAL_PINS_FILE)


def save_manual_pins(pins: dict[str, Any]) -> None:
    """Save manually verified pins to geocache/manual_pins.json."""
    atomic_write(MANUAL_PINS_FILE, json.dumps(pins, indent=2) + "\n")


def atomic_write(path: Path, contents: str) -> None:
    """Replace a file only after its complete replacement has been written."""
    fd, temp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        if path.exists():
            os.fchmod(fd, path.stat().st_mode & 0o777)
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as stream:
            stream.write(contents)
        Path(temp_name).replace(path)
    finally:
        if Path(temp_name).exists():
            Path(temp_name).unlink()


def load_bboxes() -> dict[str, Any]:
    """Load authority bounding boxes."""
    if BBOX_FILE.exists():
        return json.loads(BBOX_FILE.read_text(encoding="utf-8"))
    return {}


def get_authority_bbox(authority: str, bboxes: dict[str, Any]) -> dict[str, float] | None:
    """Look up bounding box for an authority name."""
    if not authority:
        return None
    slug = re.sub(r"[^a-z0-9]+", "_", authority.lower()).strip("_")
    if slug in bboxes:
        return bboxes[slug]
    norm = normalise_key(authority)
    for k, v in bboxes.items():
        if normalise_key(k) == norm or normalise_key(k) in norm or norm in normalise_key(k):
            return v
    return None


def is_in_bbox(lat: float, lon: float, bbox: dict[str, float] | None) -> bool:
    """Return True if coordinates fall within the authority bounding box."""
    if not bbox:
        return True
    return (bbox.get("min_lat", -90) <= lat <= bbox.get("max_lat", 90) and
            bbox.get("min_lon", -180) <= lon <= bbox.get("max_lon", 180))


def reviewed_entry(authority: str, community: str, stop: str, lat: float, lon: float,
                   postcode: str = "", notes: str = "", reviewed_by: str = "",
                   source_reference: str = "", accuracy: str = "",
                   estimated_radius_m: int | None = None) -> tuple[str, dict[str, Any]]:
    bboxes = load_bboxes()
    bbox = get_authority_bbox(authority, bboxes)

    lat = round(float(lat), 5)
    lon = round(float(lon), 5)

    if bbox and not is_in_bbox(lat, lon, bbox):
        print(f"Warning: Coordinates ({lat}, {lon}) fall outside the bounding box for {authority}!")

    full_k = stop_key(authority, community, stop)

    entry = {
        "authority": authority,
        "community": community,
        "stop": stop,
        "postcode": postcode,
        "geox": lon,
        "geoy": lat,
        "source": "manual_override",
        "accuracy": accuracy,
        "estimated_radius_m": estimated_radius_m,
        "verified": True,
        "notes": notes,
        "source_reference": source_reference,
        "reviewed_by": reviewed_by,
        "reviewed_on": date.today().isoformat()
    }
    validate_override(full_k, entry)
    return full_k, entry


def apply_manual_pin(authority: str, community: str, stop: str, lat: float, lon: float,
                     postcode: str = "", notes: str = "", reviewed_by: str = "",
                     source_reference: str = "", accuracy: str = "",
                     estimated_radius_m: int | None = None) -> dict[str, Any]:
    """Record a reviewed override and update matching authority records."""
    pins = load_manual_pins()
    full_k, entry = reviewed_entry(authority, community, stop, lat, lon, postcode, notes,
                                   reviewed_by, source_reference, accuracy, estimated_radius_m)
    changes = prepare_authority_updates({full_k: entry})
    pins[full_k] = entry
    save_manual_pins(pins)
    write_authority_updates(changes)
    print(f"✓ Saved reviewed override for [{authority}] {community} - {stop}: {lat}, {lon}")
    return entry


def prepare_authority_updates(entries: dict[str, Any]) -> dict[Path, tuple[list[str], list[dict[str, str]]]]:
    """Read and validate every affected file before writing any changes."""
    changes = {}
    for key, entry in entries.items():
        validate_override(key, entry)
        slug = re.sub(r"[^a-z0-9]+", "_", entry["authority"].lower()).strip("_")
        csv_file = DATA_DIR / f"{slug}.csv"
        if not csv_file.exists():
            matches = [f for f in DATA_DIR.glob("*.csv")
                       if normalise_key(f.stem) == normalise_key(entry["authority"])]
            if len(matches) != 1:
                raise ValueError(f"Cannot locate a unique CSV for {entry['authority']}")
            csv_file = matches[0]
        if csv_file not in changes:
            with csv_file.open(encoding="utf-8", newline="") as stream:
                reader = csv.DictReader(stream)
                if not reader.fieldnames:
                    raise ValueError(f"Missing CSV header in {csv_file}")
                changes[csv_file] = (reader.fieldnames, list(reader))
        _, rows = changes[csv_file]
        matches = [row for row in rows
                   if stop_key(row.get("local_authority") or row.get("Local authority"),
                               row.get("community") or row.get("Community"),
                               row.get("stop") or row.get("Stop"),
                               (row.get("route") or row.get("Route")) if entry.get("route") else None) == key]
        if not matches:
            raise ValueError(f"No stop found for {entry['authority']} / {entry['community']} / {entry['stop']}")
        for row in matches:
            row["geox" if "geox" in row else "GeoX"] = f"{float(entry['geox']):.5f}"
            row["geoy" if "geoy" in row else "GeoY"] = f"{float(entry['geoy']):.5f}"
            if entry.get("postcode"):
                row["postcode" if "postcode" in row else "Postcode"] = entry["postcode"]
    return changes


def write_authority_updates(changes: dict[Path, tuple[list[str], list[dict[str, str]]]]) -> None:
    for path, (fieldnames, rows) in changes.items():
        output = io.StringIO(newline="")
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
        atomic_write(path, output.getvalue())
        print(f"Updated {path.name}")


def determine_accuracy_tier(row: dict[str, str], manual_pins: dict[str, Any]) -> tuple[str, str, int, str]:
    """Determine accuracy tier, source, estimated error radius, and review priority."""
    tier, source, radius, _ = determine_accuracy(row, manual_pins)
    return tier, source, radius, "High" if tier in ("community", "unlocated") else "Low"


def export_review_queue(output_path: Path) -> None:
    """Export all stops prioritized by review need into a CSV spreadsheet."""
    stops_file = DATA_DIR / "uk_mobile_library_stops.csv"
    if not stops_file.exists():
        print(f"Error: {stops_file} does not exist. Run scripts/combine.py first.")
        return

    manual_pins = load_manual_pins()
    with open(stops_file, mode="r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    # Load authoritative 5-tier accuracy and plausibility flags when available
    acc_lookup = {}
    acc_file = DATA_DIR / "uk_mobile_library_stops_accuracy.csv"
    if acc_file.exists():
        with open(acc_file, mode="r", encoding="utf-8") as f:
            for ar in csv.DictReader(f):
                acc_lookup[(ar["local_authority"], ar["mobile_name"], ar["route"], ar["stop"])] = (
                    ar["accuracy_tier"], ar["geocoding_source"], int(ar.get("estimated_radius_m") or 200)
                )

    plaus_flagged = {}
    plaus_file = DATA_DIR / "uk_mobile_library_plausibility.csv"
    if plaus_file.exists():
        with open(plaus_file, mode="r", encoding="utf-8") as f:
            for pr in csv.DictReader(f):
                k = (pr["local_authority"], pr["mobile_name"], pr["route"], pr["stop"])
                plaus_flagged.setdefault(k, []).append(pr["detail"])
                if " -> " in pr["stop"]:
                    a_s, b_s = pr["stop"].split(" -> ", 1)
                    plaus_flagged.setdefault((pr["local_authority"], pr["mobile_name"], pr["route"], a_s), []).append(pr["detail"])
                    plaus_flagged.setdefault((pr["local_authority"], pr["mobile_name"], pr["route"], b_s), []).append(pr["detail"])

    with (ROOT / "services.csv").open(encoding="utf-8", newline="") as stream:
        authorities = {row["dataset_slug"]: row["local_authority"]
                       for row in csv.DictReader(stream)
                       if row["dataset_slug"] and row["status"] != "Dissolved Historic Council"}
    route_issues = {}
    with (DATA_DIR / "uk_mobile_library_route_omissions.csv").open(
            encoding="utf-8", newline="") as stream:
        for omission in csv.DictReader(stream):
            slug = omission["dataset_slug"]
            if slug not in authorities:
                raise ValueError(f"No authority found for omitted route dataset {slug}")
            key = (authorities[slug], omission["mobile"], omission["route"])
            route_issues.setdefault(key, []).append(omission["reason"])

    short_street_words = ("close", "court", "mews", "gardens", "cul-de-sac", "crescent", "walk", "grove", "place")

    queue = []
    for r in rows:
        auth = r.get("local_authority") or r.get("Local authority", "")
        mob = r.get("mobile_name") or r.get("Mobile name", "")
        rt = r.get("route") or r.get("Route", "")
        comm = r.get("community") or r.get("Community", "")
        stop = r.get("stop") or r.get("Stop", "")
        addr = r.get("address") or r.get("Address", "")
        pc = r.get("postcode") or r.get("Postcode", "")
        lat = r.get("geoy") or r.get("GeoY", "")
        lon = r.get("geox") or r.get("GeoX", "")
        freq_raw = r.get("frequency") or r.get("Frequency", "")
        visit_freq = describe_frequency(freq_raw)

        k4 = (auth, mob, rt, stop)
        if k4 in acc_lookup:
            tier, source, radius_m = acc_lookup[k4]
        else:
            tier, source, radius_m, _ = determine_accuracy_tier(r, manual_pins)

        route_notes = route_issues.get((auth, mob, rt), [])
        plaus_notes = "; ".join(plaus_flagged.get(k4, [])[:2] +
                                [f"Route omitted: {reason}" for reason in route_notes])
        travel_issue = any(reason.startswith("Estimated travel from ") for reason in route_notes)
        if (k4 in plaus_flagged or travel_issue) and tier in ("postcode", "street", "community"):
            priority = "Critical"
        elif tier in ("community", "unlocated"):
            priority = "High"
        elif tier == "street" and not any(w in stop.lower() for w in short_street_words):
            priority = "Medium"
        else:
            priority = "Low"

        # Build helpful Google search and Street View URLs
        query = f"{stop}, {comm}, {pc}, {auth}, UK".strip(", ")
        gmaps_search = f"https://www.google.com/maps/search/?api=1&query={urllib.parse.quote(query)}"
        streetview_link = f"https://www.google.com/maps/@?api=1&map_action=pano&viewpoint={lat},{lon}" if lat and lon else ""

        queue.append({
            "review_priority": priority,
            "accuracy_tier": tier,
            "estimated_radius_m": radius_m,
            "local_authority": auth,
            "community": comm,
            "stop": stop,
            "address": addr,
            "postcode": pc,
            "visit_frequency": visit_freq,
            "current_latitude": lat,
            "current_longitude": lon,
            "geocoding_source": source,
            "google_maps_search": gmaps_search,
            "streetview_link": streetview_link,
            "new_latitude": "",
            "new_longitude": "",
            "verified": "",
            "reviewed_by": "",
            "source_reference": "",
            "new_accuracy_tier": "",
            "new_estimated_radius_m": "",
            "verification_notes": "",
            "notes": plaus_notes
        })

    # Sort Critical -> High -> Medium -> Low
    priority_order = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
    queue.sort(key=lambda q: (priority_order.get(q["review_priority"], 4),
                              -q["estimated_radius_m"], q["local_authority"], q["community"]))

    fieldnames = [
        "review_priority", "accuracy_tier", "estimated_radius_m", "local_authority",
        "community", "stop", "address", "postcode", "visit_frequency", "current_latitude", "current_longitude",
        "geocoding_source", "google_maps_search", "streetview_link",
        "new_latitude", "new_longitude", "verified", "reviewed_by", "source_reference",
        "new_accuracy_tier", "new_estimated_radius_m", "verification_notes", "notes"
    ]

    with open(output_path, mode="w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(queue)

    crit_c = sum(1 for q in queue if q["review_priority"] == "Critical")
    high_c = sum(1 for q in queue if q["review_priority"] == "High")
    med_c = sum(1 for q in queue if q["review_priority"] == "Medium")
    low_c = sum(1 for q in queue if q["review_priority"] == "Low")
    print(f"✓ Exported {len(queue)} stops to {output_path}")
    print(f"  Priority breakdown: Critical={crit_c} (plausibility-flagged), High={high_c} (community), Medium={med_c} (unflagged streets), Low={low_c} (short cul-de-sacs/postcode/exact)")


def import_review_queue(queue_path: Path) -> None:
    """Import user-completed coordinates from a review spreadsheet and lock them as manual pins."""
    if not queue_path.exists():
        raise FileNotFoundError(f"Review queue does not exist: {queue_path}")

    with open(queue_path, mode="r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    entries = {}
    for r in rows:
        new_lat = r.get("new_latitude", "").strip()
        new_lon = r.get("new_longitude", "").strip()
        if new_lat or new_lon:
            if not new_lat or not new_lon:
                raise ValueError(f"Both coordinates are required for {r.get('stop')}")
            lat, lon = float(new_lat), float(new_lon)
            auth = r.get("local_authority", "")
            comm = r.get("community", "")
            stop = r.get("stop", "")
            pc = r.get("postcode", "")
            notes = r.get("verification_notes", "").strip()
            reviewer = r.get("reviewed_by", "").strip()
            source_reference = r.get("source_reference", "").strip()
            if r.get("verified", "").strip().lower() != "yes":
                raise ValueError(f"Review requires verified=yes for {stop}")
            radius = r.get("new_estimated_radius_m", "").strip()
            if not radius.isdecimal():
                raise ValueError(f"Review requires an estimated radius in metres for {stop}")
            key, entry = reviewed_entry(auth, comm, stop, lat, lon, pc, notes, reviewer, source_reference,
                                        r.get("new_accuracy_tier", "").strip(), int(radius))
            if key in entries and entries[key] != entry:
                raise ValueError(f"Conflicting reviews for {auth} / {comm} / {stop}")
            entries[key] = entry

    if entries:
        pins = load_manual_pins()
        changes = prepare_authority_updates(entries)
        pins.update(entries)
        save_manual_pins(pins)
        write_authority_updates(changes)
    print(f"Imported {len(entries)} reviewed overrides.")


def interactive_review(limit: int = 10) -> None:
    """Interactive console session walking through top high-priority stops."""
    stops_file = DATA_DIR / "uk_mobile_library_stops.csv"
    if not stops_file.exists():
        print("Run scripts/combine.py first.")
        return

    manual_pins = load_manual_pins()
    with open(stops_file, mode="r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    high_priority = []
    for r in rows:
        tier, source, radius, priority = determine_accuracy_tier(r, manual_pins)
        if priority == "High":
            high_priority.append(r)

    print(f"\nFound {len(high_priority)} High-priority stops needing manual review.")
    print(f"Showing up to {limit} stops. Press Enter without typing coordinates to skip.\n")

    for i, r in enumerate(high_priority[:limit], start=1):
        auth = r.get("local_authority") or r.get("Local authority", "")
        comm = r.get("community") or r.get("Community", "")
        stop = r.get("stop") or r.get("Stop", "")
        addr = r.get("address") or r.get("Address", "")
        pc = r.get("postcode") or r.get("Postcode", "")
        lat = r.get("geoy") or r.get("GeoY", "")
        lon = r.get("geox") or r.get("GeoX", "")

        query = f"{stop}, {comm}, {pc}, {auth}, UK".strip(", ")
        gmaps = f"https://www.google.com/maps/search/?api=1&query={urllib.parse.quote(query)}"
        streetview = f"https://www.google.com/maps/@?api=1&map_action=pano&viewpoint={lat},{lon}" if lat and lon else ""

        print(f"[{i}/{min(limit, len(high_priority))}] {auth} | {comm} - {stop}")
        if addr:
            print(f"  Address:  {addr}")
        if pc:
            print(f"  Postcode: {pc}")
        print(f"  Current:  {lat}, {lon} (Estimated radius: ~1km)")
        print(f"  Map link: {gmaps}")
        if streetview:
            print(f"  Street View: {streetview}")

        val = input("  Enter 'lat, lon' or notes (or press Enter to skip): ").strip()
        if val:
            coords = re.findall(r"[-+]?\d*\.\d+|\d+", val)
            if len(coords) >= 2:
                reviewer = input("  Reviewed by: ").strip()
                source_reference = input("  Source reference: ").strip()
                accuracy = input("  Accuracy tier (exact/landmark/street/postcode/community): ").strip()
                estimated_radius_m = int(input("  Estimated radius in metres: ").strip())
                notes = input("  Verification evidence: ").strip()
                apply_manual_pin(auth, comm, stop, float(coords[0]), float(coords[1]), pc,
                                 notes=notes, reviewed_by=reviewer, source_reference=source_reference,
                                 accuracy=accuracy, estimated_radius_m=estimated_radius_m)
            else:
                print("  Skipped (coordinates not recognized).")
        print()


def main() -> None:
    parser = argparse.ArgumentParser(description="Manual Geocoding and Verification Tool")
    parser.add_argument("--export-queue", action="store_true", help="Export review queue to data/geocoding_review_queue.csv")
    parser.add_argument("--import-queue", type=str, help="Import completed coordinates from a CSV spreadsheet")
    parser.add_argument("--review", action="store_true", help="Start interactive review in terminal")
    parser.add_argument("--limit", type=int, default=10, help="Number of stops to review in terminal session")
    parser.add_argument("--update", action="store_true", help="Update a single stop directly")
    parser.add_argument("--authority", type=str, help="Council / authority name")
    parser.add_argument("--community", type=str, default="", help="Community / village name")
    parser.add_argument("--stop", type=str, help="Stop name")
    parser.add_argument("--lat", type=float, help="Latitude")
    parser.add_argument("--lon", type=float, help="Longitude")
    parser.add_argument("--postcode", type=str, default="", help="Postcode")
    parser.add_argument("--notes", type=str, default="", help="Verification evidence")
    parser.add_argument("--reviewed-by", type=str, default="", help="Person or team who verified the location")
    parser.add_argument("--source-reference", type=str, default="", help="Source used for the coordinates")
    parser.add_argument("--accuracy", choices=["exact", "landmark", "street", "postcode", "community"])
    parser.add_argument("--estimated-radius-m", type=int, help="Estimated uncertainty radius in metres")
    parser.add_argument("--apply-overrides", action="store_true", help="Reapply reviewed overrides after refreshing council data")

    args = parser.parse_args()

    if args.export_queue:
        export_review_queue(DATA_DIR / "geocoding_review_queue.csv")
    elif args.import_queue:
        import_review_queue(Path(args.import_queue))
    elif args.update:
        if not all((args.authority, args.community, args.stop, args.reviewed_by, args.source_reference,
                    args.notes, args.accuracy)) or args.lat is None or args.lon is None or args.estimated_radius_m is None:
            parser.error("--update requires stop details, coordinates, reviewer, source, notes, accuracy and estimated radius")
        apply_manual_pin(args.authority, args.community, args.stop, args.lat, args.lon, args.postcode,
                         notes=args.notes, reviewed_by=args.reviewed_by, source_reference=args.source_reference,
                         accuracy=args.accuracy, estimated_radius_m=args.estimated_radius_m)
    elif args.apply_overrides:
        write_authority_updates(prepare_authority_updates(load_manual_pins()))
    elif args.review:
        interactive_review(limit=args.limit)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
