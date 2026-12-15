"""
Fixes wrong-town geocoding outliers caught by audit_plausibility.py using:
1. Triple / Skip-2 corridor bracketing: for non-exact stops B between plausible anchors
   A and C (within 2 hops, d_AC < 45 km) with detour excess > 15 km and ratio > 3.0.
2. Endpoint repair: for first/last stops on a route whose single-leg distance > 25 km
   and routed duration exceeds scheduled gap by > 20 min.

Queries Nominatim & Postcodes.io strictly bounded to the local route corridor
(+-0.40 deg lon / +-0.25 deg lat) and only accepts fixes that cut excess/distance by > 60%
and fall inside the authority bbox.
"""

import csv
import json
import math
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STOPS_CSV = ROOT / 'data' / 'uk_mobile_library_stops.csv'
ROUTES_CSV = ROOT / 'data' / 'uk_mobile_library_routes.csv'
ACCURACY_CSV = ROOT / 'data' / 'uk_mobile_library_stops_accuracy.csv'
SERVICES_CSV = ROOT / 'services.csv'

sys.path.insert(0, str(ROOT / 'scripts'))
from geocoder import Geocoder, normalise_key


def haversine_km(lon1, lat1, lon2, lat2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def to_min(t):
    try:
        h, m = map(int, t.strip().split(':'))
        return h * 60 + m
    except Exception:
        return None


def clean_stop_text(s):
    s = re.sub(r'^(?:outside|opp\.?|opposite|near|adj\.?|adjacent)\s+', '', (s or '').strip(), flags=re.I)
    s = re.sub(r'\s*\([^)]*\)', '', s)
    s = re.sub(r'\s+-\s+house\s+call.*$', '', s, flags=re.I)
    s = re.sub(r'\s+\d+$', '', s)
    return s.strip()


def nom_bounded(q, min_lon, min_lat, max_lon, max_lat):
    url = (
        f"https://nominatim.openstreetmap.org/search?q={urllib.parse.quote(q)}"
        f"&format=json&countrycodes=gb&limit=1&bounded=1"
        f"&viewbox={min_lon},{max_lat},{max_lon},{min_lat}"
    )
    req = urllib.request.Request(url, headers={'User-Agent': 'LibrariesHacked-CorridorRepair/1.0'})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            res = json.loads(r.read().decode('utf-8'))
            if res:
                return float(res[0]['lon']), float(res[0]['lat']), res[0].get('display_name', '')[:65]
    except Exception:
        pass
    return None


def places_bounded(q, mx, my, max_km=40.0):
    if not q or len(q) < 3:
        return None
    url = f"https://api.postcodes.io/places?q={urllib.parse.quote(q)}"
    req = urllib.request.Request(url, headers={'User-Agent': 'LibrariesHacked-CorridorRepair/1.0'})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            res = json.loads(r.read().decode('utf-8')).get('result') or []
            best = None
            best_d = max_km
            for item in res:
                lon, lat = float(item['longitude']), float(item['latitude'])
                d = haversine_km(mx, my, lon, lat)
                if d < best_d:
                    best_d = d
                    best = (lon, lat, f"{item.get('name_1', q)} ({item.get('outcode', '')}, Postcodes.io)")
            return best
    except Exception:
        return None


def lookup_in_corridor(b, mx, my):
    c_stop = clean_stop_text(b['stop'])
    c_comm = clean_stop_text(b['community'])
    hit = None
    src = 'nominatim'
    if c_stop and c_comm and c_stop.lower() != c_comm.lower():
        hit = nom_bounded(f"{c_stop}, {c_comm}", mx - 0.40, my - 0.25, mx + 0.40, my + 0.25)
        time.sleep(1.05)
    if not hit and c_comm:
        hit = nom_bounded(c_comm, mx - 0.40, my - 0.25, mx + 0.40, my + 0.25)
        time.sleep(1.05)
    if not hit and c_comm:
        hit = places_bounded(c_comm, mx, my, max_km=40.0)
        src = 'place_api'
    return hit, src


def run():
    acc = {(r['local_authority'], r['mobile_name'], r['route'], r['stop']): r['accuracy_tier']
           for r in csv.DictReader(open(ACCURACY_CSV, encoding='utf-8'))}
    slug_map = {
        r['local_authority']: r['dataset_slug']
        for r in csv.DictReader(open(SERVICES_CSV, encoding='utf-8'))
        if r.get('dataset_slug') and r.get('status') != 'Dissolved Historic Council'
    }
    leg_dur = {}
    if ROUTES_CSV.exists():
        for r in csv.DictReader(open(ROUTES_CSV, encoding='utf-8')):
            leg_dur[(r['local_authority'], r['mobile'], r['route'], r['origin_stop'], r['destination_stop'])] = (
                float(r.get('distance', 0) or 0) / 1000.0,
                float(r.get('duration', 0) or 0) / 60.0,
            )

    by_rt = defaultdict(list)
    for r in csv.DictReader(open(STOPS_CSV, encoding='utf-8')):
        if r.get('geox') and r.get('geoy'):
            by_rt[(r['local_authority'], r['mobile_name'], r['route'])].append(r)

    geocoder = Geocoder()
    fixes = {}
    seen = set()

    for (auth, mob, rt), stops in sorted(by_rt.items()):
        stops.sort(key=lambda s: s.get('arrival', ''))
        n = len(stops)
        if n < 2:
            continue
        bbox = geocoder.get_bbox(auth)

        # Pass 1: Interior stops B bracketed by anchors within +-2 hops
        for i in range(1, n - 1):
            b = stops[i]
            if acc.get((auth, mob, rt, b['stop']), '') not in ('postcode', 'street', 'community'):
                continue
            key = (auth, b['community'], b['stop'])
            if key in seen:
                continue
            bx, by = float(b['geox']), float(b['geoy'])
            best_anchor = None
            for li in (i - 1, i - 2):
                if li < 0: continue
                for ri in (i + 1, i + 2):
                    if ri >= n: continue
                    a, c = stops[li], stops[ri]
                    ax, ay = float(a['geox']), float(a['geoy'])
                    cx, cy = float(c['geox']), float(c['geoy'])
                    dac = haversine_km(ax, ay, cx, cy)
                    if dac >= 45.0: continue
                    dab, dbc = haversine_km(ax, ay, bx, by), haversine_km(bx, by, cx, cy)
                    excess = dab + dbc - dac
                    if dab > 3.0 and dbc > 3.0 and excess > 15.0 and (dab + dbc) / max(dac, 0.2) > 3.0:
                        best_anchor = (ax, ay, cx, cy, dac, excess)
                        break
                if best_anchor:
                    break
            if not best_anchor:
                continue

            seen.add(key)
            ax, ay, cx, cy, dac, excess = best_anchor
            mx, my = (ax + cx) / 2.0, (ay + cy) / 2.0
            hit, src = lookup_in_corridor(b, mx, my)
            if not hit:
                continue
            nx, ny, disp = hit
            if not geocoder.is_in_bbox(ny, nx, bbox):
                continue
            new_excess = haversine_km(ax, ay, nx, ny) + haversine_km(nx, ny, cx, cy) - dac
            if new_excess < excess * 0.4:
                fixes[key] = (round(nx, 5), round(ny, 5), src, disp, round(excess, 1), round(new_excess, 1))
                print(f"FIX CORRIDOR {auth:18s} | {b['community']} / {b['stop']} | {excess:.1f}->{new_excess:.1f}km | {disp}")

        # Pass 2: Route endpoints (first / last stop) with large travel_time_mismatch
        for idx, nbr_idx in [(0, 1), (n - 1, n - 2)]:
            b, nbr = stops[idx], stops[nbr_idx]
            if acc.get((auth, mob, rt, b['stop']), '') not in ('postcode', 'street', 'community'):
                continue
            key = (auth, b['community'], b['stop'])
            if key in seen or key in fixes:
                continue
            a_st, d_st = (b, nbr) if idx == 0 else (nbr, b)
            dist_km, dur_min = leg_dur.get((auth, mob, rt, a_st['stop'], d_st['stop']), (0.0, 0.0))
            dep_a, arr_d = to_min(a_st.get('departure', '')), to_min(d_st.get('arrival', ''))
            if dep_a is None or arr_d is None or arr_d < dep_a:
                continue
            sched_min = arr_d - dep_a
            old_dist = haversine_km(float(b['geox']), float(b['geoy']), float(nbr['geox']), float(nbr['geoy']))
            if not (old_dist > 25.0 and dur_min > sched_min + 20.0):
                continue

            seen.add(key)
            nx0, ny0 = float(nbr['geox']), float(nbr['geoy'])
            hit, src = lookup_in_corridor(b, nx0, ny0)
            if not hit:
                continue
            nx, ny, disp = hit
            if not geocoder.is_in_bbox(ny, nx, bbox):
                continue
            new_dist = haversine_km(nx, ny, nx0, ny0)
            if new_dist < old_dist * 0.4:
                fixes[key] = (round(nx, 5), round(ny, 5), src, disp, round(old_dist, 1), round(new_dist, 1))
                print(f"FIX ENDPOINT {auth:18s} | {b['community']} / {b['stop']} | {old_dist:.1f}->{new_dist:.1f}km | {disp}")

    if not fixes:
        print("No additional corridor/endpoint fixes found.")
        return []

    by_auth = defaultdict(dict)
    for (auth, comm, stop), val in fixes.items():
        by_auth[auth][(comm, stop)] = val
        full_k = f"{normalise_key(auth)}::{normalise_key(comm)}::{normalise_key(stop)}"
        geocoder.reference_stops[full_k] = {
            'authority': auth,
            'community': comm,
            'stop': stop,
            'postcode': '',
            'geox': val[0],
            'geoy': val[1],
            'source': val[2],
            'notes': f"Automated corridor/endpoint repair ({val[4]} -> {val[5]} km)",
        }

    geocoder.save_caches()
    touched = []
    for auth, auth_fixes in by_auth.items():
        slug = slug_map.get(auth)
        if not slug:
            continue
        csv_path = ROOT / 'data' / f'{slug}.csv'
        with open(csv_path, encoding='utf-8', newline='') as f:
            reader = csv.DictReader(f)
            fields = reader.fieldnames
            rows = list(reader)
        changed = 0
        for r in rows:
            k = (r['community'], r['stop'])
            if k in auth_fixes:
                r['geox'] = f"{auth_fixes[k][0]:.5f}"
                r['geoy'] = f"{auth_fixes[k][1]:.5f}"
                r['postcode'] = ''
                changed += 1
        if changed:
            with open(csv_path, 'w', encoding='utf-8', newline='') as f:
                w = csv.DictWriter(f, fieldnames=fields, lineterminator='\n')
                w.writeheader()
                w.writerows(rows)
            touched.append(slug)
            print(f"Updated {changed} rows in data/{slug}.csv")

    print(f"Total repaired: {len(fixes)} across {len(touched)} authorities: {sorted(touched)}")
    return sorted(touched)


if __name__ == '__main__':
    run()
