"""Explicitly reviewed, stop-specific location overrides."""

import json
import math
import re
from datetime import date
from pathlib import Path

OVERRIDES_FILE = Path(__file__).resolve().parent.parent / 'geocache' / 'manual_pins.json'


def stop_key(authority, community, stop, route=None):
    values = [authority, community, stop]
    if route:
        values.append(route)
    parts = [re.sub(r'[^a-z0-9]', '', str(value or '').lower())
             for value in values]
    if not all(parts):
        raise ValueError('A reviewed location requires an authority, community and stop')
    return '::'.join(parts)


def validate_override(key, entry):
    if not isinstance(entry, dict):
        raise ValueError(f'Invalid location override {key}')
    if entry.get('source') != 'manual_override' or entry.get('verified') is not True:
        raise ValueError(f'Location override {key} has not been explicitly verified')
    if not all(isinstance(entry.get(field), str) and entry[field].strip()
               for field in ('reviewed_by', 'notes', 'source_reference')):
        raise ValueError(f'Location override {key} needs a reviewer, source reference and verification notes')
    if entry.get('accuracy') not in ('exact', 'landmark', 'street', 'postcode', 'community'):
        raise ValueError(f'Location override {key} needs an accuracy tier')
    radius = entry.get('estimated_radius_m')
    if not isinstance(radius, int) or isinstance(radius, bool) or radius <= 0:
        raise ValueError(f'Location override {key} needs a positive estimated radius in metres')
    if not isinstance(entry.get('postcode', ''), str):
        raise ValueError(f'Invalid postcode for {key}')
    try:
        reviewed_on = date.fromisoformat(entry['reviewed_on'])
        if reviewed_on.isoformat() != entry['reviewed_on']:
            raise ValueError('Review date must use YYYY-MM-DD')
        x, y = float(entry['geox']), float(entry['geoy'])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f'Invalid review date or coordinates for {key}') from exc
    if not math.isfinite(x) or not math.isfinite(y) or not (-180 <= x <= 180 and -90 <= y <= 90):
        raise ValueError(f'Invalid coordinates for {key}')
    if stop_key(entry.get('authority'), entry.get('community'), entry.get('stop'), entry.get('route')) != key:
        raise ValueError(f'Location override key does not match stop details: {key}')
    return entry


def load_overrides(path=OVERRIDES_FILE):
    if not path.exists():
        raise FileNotFoundError(f'Location override file is missing: {path}')
    entries = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(entries, dict):
        raise ValueError(f'Location overrides must be an object: {path}')
    for key, entry in entries.items():
        validate_override(key, entry)
    return entries


def find_override(overrides, authority, community, stop, route=None):
    if not authority or not community or not stop:
        return None
    if route:
        scoped = overrides.get(stop_key(authority, community, stop, route))
        if scoped is not None:
            return scoped
    return overrides.get(stop_key(authority, community, stop))


def override_row(row, overrides):
    entry = find_override(overrides, row.get('local_authority') or row.get('Local authority'),
                          row.get('community') or row.get('Community'),
                          row.get('stop') or row.get('Stop'),
                          row.get('route') or row.get('Route'))
    if entry is not None:
        row['geox' if 'geox' in row else 'GeoX'] = f"{float(entry['geox']):.5f}"
        row['geoy' if 'geoy' in row else 'GeoY'] = f"{float(entry['geoy']):.5f}"
        if entry.get('postcode'):
            row['postcode' if 'postcode' in row else 'Postcode'] = entry['postcode']
    return row


def require_applied(row, overrides):
    entry = find_override(overrides, row.get('local_authority') or row.get('Local authority'),
                          row.get('community') or row.get('Community'),
                          row.get('stop') or row.get('Stop'),
                          row.get('route') or row.get('Route'))
    if entry is None:
        return
    try:
        matches = (round(float(row.get('geox') or row.get('GeoX')), 5) == round(float(entry['geox']), 5)
                   and round(float(row.get('geoy') or row.get('GeoY')), 5) == round(float(entry['geoy']), 5))
    except (TypeError, ValueError):
        matches = False
    if entry.get('postcode'):
        matches = matches and (row.get('postcode') or row.get('Postcode') or '').strip().upper() == entry['postcode'].strip().upper()
    if not matches:
        raise ValueError('A reviewed location override has not been applied to '
                         f"{entry['authority']} / {entry['community']} / {entry['stop']}; "
                         'run python scripts/manual_geocode.py --apply-overrides, then rebuild routes')
