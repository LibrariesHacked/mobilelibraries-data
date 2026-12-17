"""
Finds which stop coordinates can be traced to a council's own archived GIS/map data.

For the councils that publish stop coordinates (ArcGIS, GeoJSON, KML, map web services),
each stop in data/<council>.csv is compared with every coordinate pair found in the
archived raw files under raw/. Coordinates are matched in WGS84 (within ~2 m) or British
National Grid (within 2 m). Stops that match are written to geocache/gis_verified_stops.json
and are the only stops that combine.py grades as `exact` / `council_gis`.

Usage: python scripts/verify_gis_provenance.py
"""

import csv
import json
import os
import re
import sys
from pathlib import Path

import numpy as np
from pyproj import Transformer

SCRIPTS_DIR = Path(__file__).resolve().parent
ROOT = SCRIPTS_DIR.parent
RAW_DIR = ROOT / 'raw'
DATA_DIR = ROOT / 'data'
OUTPUT = ROOT / 'geocache' / 'gis_verified_stops.json'

# Councils that publish stop coordinates: local authority name -> dataset slug (data/<slug>.csv, raw/<slug>*)
GIS_COUNCILS = {
    'Shropshire': 'shropshire',
    'Lancashire': 'lancashire',
    'Essex': 'essex',
    'Norfolk': 'norfolk',
    'Worcestershire': 'worcestershire',
    'North Lincolnshire': 'north_lincolnshire',
    'York': 'york',
    'City of Edinburgh': 'edinburgh',
    'Cambridgeshire': 'cambridgeshire',
    'Bath and North East Somerset': 'bath_and_north_east_somerset',
    'The Scottish Borders': 'the_scottish_borders',
    'Portsmouth': 'portsmouth',
}

NUMBER_RE = re.compile(r'-?\d+\.\d+')
TEXT_SUFFIXES = {'.json', '.geojson', '.kml', '.csv', '.txt', '.html', '.xml'}
WGS84_TOLERANCE_DEG = 2e-5
BNG_TOLERANCE_M = 2.0

to_bng = Transformer.from_crs(4326, 27700, always_xy=True)


def normalise_key(text):
    return re.sub(r'[^a-z0-9]', '', str(text or '').lower())


def stop_evidence_key(authority, community, stop, geox, geoy):
    """Key shared with combine.py: authority::community::stop@lon,lat (5 dp)."""
    return f"{normalise_key(authority)}::{normalise_key(community)}::{normalise_key(stop)}@{float(geox):.5f},{float(geoy):.5f}"


def raw_numbers(slug):
    """All decimal numbers in the council's raw text sources, in file order."""
    paths = [p for p in RAW_DIR.glob(f'{slug}.*') if p.is_file()]
    folder = RAW_DIR / slug
    if folder.is_dir():
        paths += [p for p in folder.rglob('*') if p.is_file()]
    values = []
    for path in paths:
        if path.suffix.lower() not in TEXT_SUFFIXES and path.suffix:
            continue
        text = path.read_text(encoding='utf-8', errors='ignore')
        values.extend(float(x) for x in NUMBER_RE.findall(text))
    return np.array(values)


def verify():
    verified = []
    for authority, slug in GIS_COUNCILS.items():
        csv_path = DATA_DIR / f'{slug}.csv'
        if not csv_path.exists():
            continue
        values = raw_numbers(slug)
        if len(values) < 2:
            print(f"{authority}: no coordinate data in raw/ - nothing verified")
            continue
        first, second = values[:-1], values[1:]
        with open(csv_path, encoding='utf-8', newline='') as f:
            rows = [r for r in csv.DictReader(f) if r.get('geox') and r.get('geoy')]
        matched = 0
        for r in rows:
            x, y = float(r['geox']), float(r['geoy'])
            wgs = (
                ((np.abs(first - x) < WGS84_TOLERANCE_DEG) & (np.abs(second - y) < WGS84_TOLERANCE_DEG))
                | ((np.abs(first - y) < WGS84_TOLERANCE_DEG) & (np.abs(second - x) < WGS84_TOLERANCE_DEG))
            )
            hit = wgs.any()
            if not hit:
                e, n = to_bng.transform(x, y)
                hit = ((np.abs(first - e) < BNG_TOLERANCE_M) & (np.abs(second - n) < BNG_TOLERANCE_M)).any()
            if hit:
                matched += 1
                verified.append(stop_evidence_key(r['local_authority'], r['community'], r['stop'], x, y))
        print(f"{authority}: {matched}/{len(rows)} stops traced to council map data")

    OUTPUT.write_text(json.dumps(sorted(set(verified)), indent=0) + '\n', encoding='utf-8', newline='\n')
    print(f"Saved {len(set(verified))} evidence keys to {OUTPUT.relative_to(ROOT)}")


if __name__ == '__main__':
    os.chdir(ROOT)
    sys.exit(verify())
