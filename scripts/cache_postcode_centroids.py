"""
Caches the Postcodes.io centroid (longitude, latitude) of every postcode used in the stop data
to geocache/postcode_centroids.json, so coordinate-vs-postcode checks can run offline in combine.py.

Usage: python scripts/cache_postcode_centroids.py
"""

import csv
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / 'data'
CACHE = ROOT / 'geocache' / 'postcode_centroids.json'


def used_postcodes():
    postcodes = set()
    for path in DATA_DIR.glob('*.csv'):
        if path.name.startswith('uk_') or path.name.startswith('library-services'):
            continue
        with open(path, encoding='utf-8', newline='') as f:
            for row in csv.DictReader(f):
                pc = (row.get('postcode') or '').strip().upper()
                if pc:
                    postcodes.add(pc)
    return postcodes


def bulk_lookup(postcodes):
    body = json.dumps({'postcodes': postcodes}).encode('utf-8')
    req = urllib.request.Request(
        'https://api.postcodes.io/postcodes', data=body,
        headers={'Content-Type': 'application/json', 'User-Agent': 'MobileLibrariesData/1.0'}
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode('utf-8')).get('result', [])


def run():
    cache = json.loads(CACHE.read_text(encoding='utf-8')) if CACHE.exists() else {}
    todo = sorted(used_postcodes() - set(cache))
    print(f"Looking up {len(todo)} postcodes ({len(cache)} cached)...")
    for i in range(0, len(todo), 100):
        try:
            results = bulk_lookup(todo[i:i + 100])
        except Exception as e:
            print(f"Batch {i} failed: {e}")
            continue
        for item in results:
            res = item.get('result')
            if res and res.get('longitude') is not None:
                cache[item['query'].strip().upper()] = [round(res['longitude'], 5), round(res['latitude'], 5)]
    CACHE.write_text(json.dumps(cache, indent=0, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
    print(f"Saved {len(cache)} postcode centroids to {CACHE.relative_to(ROOT)}")


if __name__ == '__main__':
    run()
