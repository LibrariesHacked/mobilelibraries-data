"""
Audits stop coordinate plausibility by cross-checking timetables against road routing:
1. Travel-time plausibility: flags legs where OSRM/road duration significantly exceeds
   the scheduled timetable gap (departure -> next arrival).
2. Route doubling-back / detour check: flags intermediate stops B in (A -> B -> C)
   that jump >3 km out and double back (>6 km excess and >3.0x detour ratio).

3. Postcode consistency: flags stops whose coordinate is >5 km from the centroid of their
   own published postcode (one of the two is wrong).
4. Long legs: flags routed legs >50 km for review; they can be genuine journeys.

Outputs per-stop flags to data/uk_mobile_library_plausibility.csv (and summary counts).
"""

import csv
import json
import math
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STOPS_CSV = ROOT / 'data' / 'uk_mobile_library_stops.csv'
ROUTES_CSV = ROOT / 'data' / 'uk_mobile_library_routes.csv'
ACCURACY_CSV = ROOT / 'data' / 'uk_mobile_library_stops_accuracy.csv'
OUT_CSV = ROOT / 'data' / 'uk_mobile_library_plausibility.csv'
POSTCODE_CENTROIDS = ROOT / 'geocache' / 'postcode_centroids.json'

POSTCODE_MISMATCH_KM = 5.0
LONG_LEG_KM = 50.0


def travel_time_mismatch(scheduled_min, routed_min):
    """Flag estimated driving times substantially longer than the timetable permits."""
    return routed_min > scheduled_min + 10.0 and routed_min > max(scheduled_min * 1.8, 12.0)


def haversine_km(lon1, lat1, lon2, lat2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def to_min(t):
    try:
        h, m = map(int, t.strip().split(':'))
        return h * 60 + m
    except Exception:
        return None


def gap_description(origin, destination):
    departure = to_min(origin.get('departure', ''))
    arrival = to_min(destination.get('arrival', ''))
    if departure is None or arrival is None:
        return 'unknown'
    gap = arrival - departure
    return f'{gap} min' if gap >= 0 else f'overlap {-gap} min'


def run():
    """Run timetable-vs-routing and detour-reversal checks across all active routes."""
    stops_by_route = defaultdict(list)
    with open(STOPS_CSV, encoding='utf-8') as f:
        for r in csv.DictReader(f):
            stops_by_route[(r['local_authority'], r['mobile_name'], r['route'])].append(r)

    acc_lookup = {}
    if ACCURACY_CSV.exists():
        with open(ACCURACY_CSV, encoding='utf-8') as f:
            for r in csv.DictReader(f):
                k = (r['local_authority'], r['mobile_name'], r['route'], r['stop'])
                acc_lookup[k] = (r['accuracy_tier'], r['geocoding_source'], r['estimated_radius_m'])

    leg_lookup = {}
    if ROUTES_CSV.exists():
        with open(ROUTES_CSV, encoding='utf-8') as f:
            for r in csv.DictReader(f):
                k = (r['local_authority'], r['mobile'], r['route'], r['origin_stop'], r['destination_stop'])
                leg_lookup[k] = (float(r.get('distance', 0) or 0) / 1000.0, float(r.get('duration', 0) or 0) / 60.0)

    flags = []
    centroids = json.loads(POSTCODE_CENTROIDS.read_text(encoding='utf-8')) if POSTCODE_CENTROIDS.exists() else {}

    for (auth, mob, rt), stops in sorted(stops_by_route.items()):
        for s in stops:
            if not (s.get('geox') and s.get('geoy')):
                continue
            pc = (s.get('postcode') or '').strip().upper()
            if pc in centroids:
                d_km = haversine_km(float(s['geox']), float(s['geoy']), centroids[pc][0], centroids[pc][1])
                if d_km > POSTCODE_MISMATCH_KM:
                    tier, src, rad = acc_lookup.get((auth, mob, rt, s['stop']), ('', '', ''))
                    flags.append({
                        'check_type': 'postcode_coordinate_mismatch',
                        'local_authority': auth,
                        'mobile_name': mob,
                        'route': rt,
                        'stop': s['stop'],
                        'accuracy_tier': tier,
                        'geocoding_source': src,
                        'estimated_radius_m': rad,
                        'detail': f"Coordinate is {d_km:.1f} km from the centroid of its postcode {pc}",
                    })

        stops.sort(key=lambda s: s.get('arrival', ''))
        for i in range(len(stops) - 1):
            a, b = stops[i], stops[i + 1]
            if not all(s.get('geox') and s.get('geoy') for s in (a, b)):
                continue
            dep_a = to_min(a.get('departure', ''))
            arr_b = to_min(b.get('arrival', ''))
            dist_km, dur_min = leg_lookup.get((auth, mob, rt, a['stop'], b['stop']), (0.0, 0.0))

            if dist_km > LONG_LEG_KM:
                tier_b, src_b, rad_b = acc_lookup.get((auth, mob, rt, b['stop']), ('', '', ''))
                flags.append({
                    'check_type': 'long_leg',
                    'local_authority': auth,
                    'mobile_name': mob,
                    'route': rt,
                    'stop': f"{a['stop']} -> {b['stop']}",
                    'accuracy_tier': tier_b,
                    'geocoding_source': src_b,
                    'estimated_radius_m': rad_b,
                    'detail': (f"Routed leg is {dist_km:.1f} km ({dur_min:.0f} min); "
                               f"timetable gap: {gap_description(a, b)}. "
                               "Check locations and any unlisted activity; long journeys can be genuine."),
                })

            if dep_a is not None and arr_b is not None and arr_b >= dep_a:
                sched_min = arr_b - dep_a
                if travel_time_mismatch(sched_min, dur_min):
                    tier_b, src_b, rad_b = acc_lookup.get((auth, mob, rt, b['stop']), ('', '', ''))
                    flags.append({
                        'check_type': 'travel_time_mismatch',
                        'local_authority': auth,
                        'mobile_name': mob,
                        'route': rt,
                        'stop': f"{a['stop']} -> {b['stop']}",
                        'accuracy_tier': tier_b,
                        'geocoding_source': src_b,
                        'estimated_radius_m': rad_b,
                        'detail': f"Scheduled {sched_min} min vs routed {dur_min:.1f} min ({dist_km:.1f} km)",
                    })

        # Triple check (A -> B -> C) for sharp doubling-back
        for i in range(1, len(stops) - 1):
            a, b, c = stops[i - 1], stops[i], stops[i + 1]
            if not all(s.get('geox') and s.get('geoy') for s in (a, b, c)):
                continue
            ax, ay = float(a['geox']), float(a['geoy'])
            bx, by = float(b['geox']), float(b['geoy'])
            cx, cy = float(c['geox']), float(c['geoy'])
            dab = haversine_km(ax, ay, bx, by)
            dbc = haversine_km(bx, by, cx, cy)
            dac = haversine_km(ax, ay, cx, cy)
            excess = dab + dbc - dac
            ratio = (dab + dbc) / max(dac, 0.2)
            if dab > 3.0 and dbc > 3.0 and excess > 6.0 and ratio > 3.0:
                tier_b, src_b, rad_b = acc_lookup.get((auth, mob, rt, b['stop']), ('', '', ''))
                flags.append({
                    'check_type': 'route_detour_reversal',
                    'local_authority': auth,
                    'mobile_name': mob,
                    'route': rt,
                    'stop': b['stop'],
                    'accuracy_tier': tier_b,
                    'geocoding_source': src_b,
                    'estimated_radius_m': rad_b,
                    'detail': (f"Detour via {b['stop']} adds {excess:.1f} km ({ratio:.1f}x direct "
                               f"{a['stop']} -> {c['stop']}); timetable gaps before/after: "
                               f"{gap_description(a, b)} / {gap_description(b, c)}. "
                               "Breaks, refuelling or other unlisted activity may affect the itinerary."),
                })

    fieldnames = [
        'check_type', 'local_authority', 'mobile_name', 'route', 'stop',
        'accuracy_tier', 'geocoding_source', 'estimated_radius_m', 'detail'
    ]
    with open(OUT_CSV, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, lineterminator='\n')
        w.writeheader()
        w.writerows(flags)

    tt_cnt = sum(1 for x in flags if x['check_type'] == 'travel_time_mismatch')
    det_cnt = sum(1 for x in flags if x['check_type'] == 'route_detour_reversal')
    pc_cnt = sum(1 for x in flags if x['check_type'] == 'postcode_coordinate_mismatch')
    long_cnt = sum(1 for x in flags if x['check_type'] == 'long_leg')
    low_mod = sum(1 for x in flags if x['accuracy_tier'] in ('postcode', 'street', 'community'))
    print(f"Plausibility audit: {len(flags)} total flags ({tt_cnt} travel_time_mismatch, {det_cnt} route_detour_reversal, {pc_cnt} postcode_coordinate_mismatch, {long_cnt} long_leg; {low_mod} on non-exact/non-landmark stops)")
    return flags


if __name__ == '__main__':
    run()
