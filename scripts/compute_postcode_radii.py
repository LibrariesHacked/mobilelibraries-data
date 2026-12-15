"""
Computes local spatial uncertainty radii (simple Voronoi half-distance approximation)
for published UK postcodes used by postcode_centroid stops, via Postcodes.io bulk geolocation API.
Saves results to geocache/postcode_radii.json.
"""

import csv
import json
import statistics
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ACCURACY_CSV = ROOT / 'data' / 'uk_mobile_library_stops_accuracy.csv'
RADII_CACHE = ROOT / 'geocache' / 'postcode_radii.json'


def bulk_nearest_postcodes(queries):
    """POST up to 100 geolocation queries to Postcodes.io."""
    url = 'https://api.postcodes.io/postcodes'
    body = json.dumps({'geolocations': queries}).encode('utf-8')
    req = urllib.request.Request(
        url, data=body,
        headers={'Content-Type': 'application/json', 'User-Agent': 'MobileLibrariesData/1.0'}
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode('utf-8')).get('result', [])


def run():
    """Compute and cache local error radius (metres) for all published postcode_centroid stops."""
    cache = json.loads(RADII_CACHE.read_text(encoding='utf-8')) if RADII_CACHE.exists() else {}

    pc_coords = {}
    with open(ACCURACY_CSV, encoding='utf-8') as f:
        for r in csv.DictReader(f):
            if r.get('geocoding_source') == 'postcode_centroid':
                pc = (r.get('postcode') or '').strip().upper()
                if pc and pc not in cache and r.get('geox') and r.get('geoy'):
                    pc_coords[pc] = (float(r['geox']), float(r['geoy']))

    todo = sorted(pc_coords.items())
    print(f"Computing local neighbour radii for {len(todo)} published postcodes ({len(cache)} cached)...")

    for i in range(0, len(todo), 100):
        batch = todo[i:i + 100]
        queries = [
            {'longitude': lon, 'latitude': lat, 'radius': 2000, 'limit': 6}
            for _, (lon, lat) in batch
        ]
        try:
            results = bulk_nearest_postcodes(queries)
        except Exception as e:
            print(f"Batch {i} failed: {e}")
            continue

        for (pc, _), item in zip(batch, results):
            neighbours = [
                float(n['distance'])
                for n in (item.get('result') or [])
                if (n.get('postcode') or '').strip().upper() != pc and float(n.get('distance', 0)) > 0
            ]
            if neighbours:
                # Half the median distance to the nearest <=3 neighbouring postcodes approximates Voronoi radius
                nearest_3 = sorted(neighbours)[:3]
                est_radius = round(statistics.median(nearest_3) / 2.0)
                est_radius = max(25, min(2000, est_radius))
            else:
                # Sparse rural area: no other postcode within 2 km
                est_radius = 1500
            cache[pc] = est_radius

    RADII_CACHE.write_text(json.dumps(cache, indent=2, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
    vals = list(cache.values())
    print(f"Saved {len(cache)} postcode radii. Median={statistics.median(vals):.0f}m, Min={min(vals)}m, Max={max(vals)}m")


if __name__ == '__main__':
    run()
