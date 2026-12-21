"""
Unified Geocoding Engine with Reference Cache and Hierarchy Resolution.

Priority resolution strategy:
1. Explicitly reviewed stop-specific overrides.
2. Stop-specific council coordinates.
3. Suitable open-data lookups, with documented cached locations as fallback.
"""

import json
import logging
import math
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from audit_plausibility import haversine_km
from location_overrides import find_override, load_overrides

CACHE_DIR = Path(__file__).resolve().parent.parent / 'geocache'
CACHE_FILE = CACHE_DIR / 'stops_reference.json'
PLACES_CACHE_FILE = CACHE_DIR / 'places_cache.json'
BBOX_FILE = CACHE_DIR / 'authority_bboxes.json'
MANUAL_PINS_FILE = CACHE_DIR / 'manual_pins.json'


def normalise_key(text):
    """Lowercase text and strip non-alphanumeric characters for cache key matching."""
    if not text:
        return ''
    return re.sub(r'[^a-z0-9]', '', str(text).lower())


def valid_uk_coordinates(lon, lat):
    return math.isfinite(lon) and math.isfinite(lat) and -9 <= lon <= 2.5 and 49 <= lat <= 61.5


class Geocoder:
    _next_nominatim_request = 0.0

    def __init__(self):
        """Initialize stop, place, and manual pin caches and load existing JSON cache files."""
        self.manual_pins = {}
        self.reference_stops = {}
        self.places_cache = {}
        self.bboxes = {}
        self._postcode_results = {}
        self._nominatim_results = {}
        self._council_points = {}
        self._load_caches()

    def _load_caches(self):
        """Load persisted manual pins, reference stops, and place caches from disk."""
        self.manual_pins = load_overrides(MANUAL_PINS_FILE)

        for path, attribute in ((CACHE_FILE, 'reference_stops'),
                                (PLACES_CACHE_FILE, 'places_cache'),
                                (BBOX_FILE, 'bboxes')):
            if path.exists():
                value = json.loads(path.read_text(encoding='utf-8'))
                if not isinstance(value, dict):
                    raise ValueError(f'Expected an object in {path}')
                setattr(self, attribute, value)

    def get_bbox(self, authority):
        """Lookup bounding box for authority name or slug."""
        if not authority:
            return None
        slug = re.sub(r'[^a-z0-9]+', '_', authority.lower()).strip('_')
        if slug in self.bboxes:
            return self.bboxes[slug]
        norm = normalise_key(authority)
        for k, v in self.bboxes.items():
            if normalise_key(k) == norm or normalise_key(k) in norm or norm in normalise_key(k):
                return v
        return None

    def is_in_bbox(self, lat, lon, bbox):
        """Return True if (lat, lon) is within bbox."""
        if not bbox or lat is None or lon is None:
            return True
        try:
            lat, lon = float(lat), float(lon)
        except (ValueError, TypeError):
            return False
        return (bbox.get('min_lat', -90) <= lat <= bbox.get('max_lat', 90) and
                bbox.get('min_lon', -180) <= lon <= bbox.get('max_lon', 180))

    def save_caches(self):
        """Write reference and place caches without modifying reviewed overrides."""
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        CACHE_FILE.write_text(json.dumps(self.reference_stops, indent=2), encoding='utf-8')
        PLACES_CACHE_FILE.write_text(json.dumps(self.places_cache, indent=2), encoding='utf-8')

    def add_manual_pin(self, authority, community, stop, geox, geoy, postcode='', notes='', reviewed_by='',
                       source_reference='', accuracy='', estimated_radius_m=None):
        """Record an explicitly reviewed, stop-specific override."""
        from manual_geocode import apply_manual_pin
        entry = apply_manual_pin(authority, community, stop, geoy, geox, postcode, notes, reviewed_by,
                                 source_reference, accuracy, estimated_radius_m)
        self.manual_pins = load_overrides(MANUAL_PINS_FILE)
        return entry

    def _documented(self, entry, bbox):
        if not isinstance(entry, dict):
            return False
        if not all(isinstance(entry.get(field), str) and entry[field].strip()
                   for field in ('source', 'source_url')):
            return False
        try:
            lon, lat = float(entry['geox']), float(entry['geoy'])
        except (KeyError, TypeError, ValueError):
            return False
        return (valid_uk_coordinates(lon, lat)
                and (entry['source'] == 'council_gis' or self.is_in_bbox(lat, lon, bbox)))

    @staticmethod
    def _accuracy(entry):
        source = entry['source']
        accuracy = entry.get('accuracy')
        if accuracy in ('settlement', 'area'):
            return 'community'
        if accuracy:
            return accuracy
        if source == 'council_gis':
            return 'exact'
        if source == 'postcode_api':
            return 'postcode'
        if source in ('osm_settlement', 'osm_area', 'community_reference', 'council_map_estimate', 'place_api'):
            return 'community'
        return 'street'

    def resolve(self, authority, community, stop, postcode='', address='', lookup_community='', area_only=False,
                strict_authority=False):
        """
        Attempts to resolve GeoX (longitude), GeoY (latitude), and full Postcode.
        Returns coordinates, their source reference and an estimated accuracy.
        Area-only lookups avoid treating a named feature as the visit location.
        """
        auth_k = normalise_key(authority)
        comm_k = normalise_key(community)
        stop_k = normalise_key(stop)
        bbox = self.get_bbox(authority)

        full_k = f"{auth_k}::{comm_k}::{stop_k}"
        override = find_override(self.manual_pins, authority, community, stop)
        if override is not None:
            return {
                'geox': override['geox'], 'geoy': override['geoy'],
                'postcode': override.get('postcode') or postcode,
                'source': 'manual_override', 'source_url': override['source_reference'],
                'accuracy': override['accuracy']
            }
        cached = self.reference_stops.get(full_k)
        if not self._documented(cached, bbox):
            cached = None
        elif area_only and cached['source'] != 'council_gis' and self._accuracy(cached) != 'community':
            cached = None

        from _common import normalise_postcode
        clean_pc = normalise_postcode(postcode)
        if cached and (cached['source'] == 'council_gis'
                       or self._accuracy(cached) in ('exact', 'landmark', 'street')):
            return {**cached, 'source': f"ref_cache:{cached['source']}",
                    'accuracy': self._accuracy(cached)}

        candidates = []
        cached_postcode = (normalise_postcode(cached.get('postcode', ''))
                           if cached and cached['source'] == 'postcode_api' else '')
        if clean_pc and len(clean_pc.split()) == 2 and clean_pc != cached_postcode:
            if not hasattr(self, '_postcode_results'):
                self._postcode_results = {}
            if clean_pc not in self._postcode_results:
                self._postcode_results[clean_pc] = self._lookup_postcode(clean_pc)
            candidates.append(self._postcode_results[clean_pc])
        search_community = lookup_community or community
        if not area_only and stop and (cached and self._accuracy(cached) == 'postcode'
                                       or not any(self._documented(c, bbox) for c in candidates)):
            query = (stop, search_community, authority)
            if not hasattr(self, '_nominatim_results'):
                self._nominatim_results = {}
            if query not in self._nominatim_results:
                self._nominatim_results[query] = self._lookup_nominatim(*query)
            candidates.append(self._nominatim_results[query])
        if ((not cached or (strict_authority and cached['source'] == 'community_reference')) and community
                and not any(self._documented(c, bbox) for c in candidates)):
            if strict_authority:
                candidates.append(self._lookup_place(search_community, authority, strict_authority=True))
            else:
                candidates.append(self._lookup_place(search_community, authority))
        if (strict_authority and (not cached or cached['source'] == 'community_reference') and community
                and not any(self._documented(c, bbox) for c in candidates)):
            places = self._lookup_osm_places(search_community, authority)
            if len(places) == 1:
                candidates.append(places[0])

        quality = {'community': 0, 'postcode': 1, 'street': 2, 'landmark': 3, 'exact': 4}
        best = cached
        for candidate in candidates:
            if (self._documented(candidate, bbox)
                    and (not best or quality.get(self._accuracy(candidate), -1)
                         > quality.get(self._accuracy(best), -1)
                         or (best.get('source') == 'community_reference'
                             and candidate['source'] != 'community_reference'
                             and quality.get(self._accuracy(candidate), -1)
                             >= quality.get(self._accuracy(best), -1))
                         or (candidate['source'] == 'postcode_api'
                             and best.get('source') == 'postcode_api'
                             and clean_pc != normalise_postcode(best.get('postcode', ''))))):
                best = candidate
        cached_best = bool(cached) and best is cached
        if (strict_authority and best and self._accuracy(best) == 'community'
                and normalise_key(search_community) != stop_k):
            best = {**best, 'estimated_radius_m': max(10000, best.get('estimated_radius_m', 1000))}
            if cached_best:
                self.reference_stops[full_k] = best
        if cached_best:
            return {**best, 'source': f"ref_cache:{best['source']}",
                    'accuracy': self._accuracy(best)}
        if best:
            self.remember_stop(authority, community, stop, best['geox'], best['geoy'],
                               best.get('postcode', ''), best['source'], best['source_url'],
                               best.get('accuracy', ''), best.get('estimated_radius_m'))
            return best
        logging.warning("No sourced coordinate found for %s / %s / %s", authority, community, stop)
        return {'geox': '', 'geoy': '', 'postcode': clean_pc, 'source': 'none'}

    def remember_stop(self, authority, community, stop, geox, geoy, postcode='', source='', source_url='', accuracy='',
                      estimated_radius_m=None):
        """Save a stop-specific coordinate and its source reference."""
        bbox = self.get_bbox(authority)
        auth_k = normalise_key(authority)
        comm_k = normalise_key(community)
        stop_k = normalise_key(stop)

        full_k = f"{auth_k}::{comm_k}::{stop_k}"
        entry = {
            'authority': authority,
            'community': community,
            'stop': stop,
            'postcode': postcode,
            'geox': round(float(geox), 5),
            'geoy': round(float(geoy), 5),
            'source': source,
            'source_url': source_url
        }
        if accuracy:
            entry['accuracy'] = accuracy
        if estimated_radius_m is not None:
            if (not isinstance(estimated_radius_m, int) or isinstance(estimated_radius_m, bool)
                    or estimated_radius_m < 0):
                raise ValueError(f'Invalid estimated radius for {authority} / {community} / {stop}')
            entry['estimated_radius_m'] = estimated_radius_m
        if not self._documented(entry, bbox):
            raise ValueError(f'Invalid or unsourced coordinate for {authority} / {community} / {stop}')
        if source == 'council_gis':
            point = (entry['geox'], entry['geoy'])
            if full_k in self._council_points and self._council_points[full_k] != point:
                raise ValueError(f'Conflicting council coordinates for {full_k}')
            self._council_points[full_k] = point
        previous = self.reference_stops.get(full_k)
        if (self._documented(previous, bbox) and previous['source'] == 'council_gis'
                and source != 'council_gis'):
            raise ValueError(f'Cannot replace council coordinates with {source} for {full_k}')
        if (self._documented(previous, bbox) and previous['source'] == source == 'postcode_api'
                and previous.get('postcode') and postcode
                and re.sub(r'\s+', '', previous['postcode']).upper() != re.sub(r'\s+', '', postcode).upper()):
            previous_key = f"{full_k}@{float(previous['geox']):.5f},{float(previous['geoy']):.5f}"
            self.reference_stops[previous_key] = previous
            self.reference_stops[f"{full_k}@postcode:{normalise_key(previous['postcode'])}"] = previous
        self.reference_stops[full_k] = entry

    def prime_postcodes(self, postcodes):
        """Batch postcode lookups, reusing documented postcode results where available."""
        from _common import batch_lookup_postcodes, normalise_postcode

        wanted = {normalise_postcode(pc) for pc in postcodes if pc}
        wanted.discard('')
        for entry in self.reference_stops.values():
            if not self._documented(entry, None) or entry['source'] != 'postcode_api':
                continue
            pc = normalise_postcode(entry.get('postcode', ''))
            if pc in wanted:
                self._postcode_results[pc] = entry
        missing = wanted - self._postcode_results.keys()
        results = batch_lookup_postcodes(list(missing))
        for pc in missing:
            coords = results.get(pc) or results.get(pc.replace(' ', ''))
            self._postcode_results[pc] = ({
                'geoy': coords[0], 'geox': coords[1], 'postcode': pc,
                'source': 'postcode_api',
                'source_url': f"https://api.postcodes.io/postcodes/{urllib.parse.quote(pc.replace(' ', ''))}",
                'accuracy': 'postcode',
            } if coords else None)

    def _lookup_postcode(self, postcode):
        """Look up a UK postcode via postcodes.io and return coordinates dict or None."""
        q = urllib.parse.quote(postcode.replace(' ', ''))
        url = f"https://api.postcodes.io/postcodes/{q}"
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'LibrariesHacked-Data/1.0'})
            with urllib.request.urlopen(req, timeout=5) as res:
                data = json.loads(res.read().decode('utf-8'))
                if data.get('status') == 200 and data.get('result'):
                    r = data['result']
                    return {
                        'geox': round(r['longitude'], 5),
                        'geoy': round(r['latitude'], 5),
                        'postcode': r.get('postcode', postcode),
                        'source': 'postcode_api',
                        'source_url': url,
                        'accuracy': 'postcode'
                    }
        except urllib.error.HTTPError as exc:
            if exc.code != 404:
                logging.warning("Postcode lookup failed for %s: %s", postcode, exc)
        except (urllib.error.URLError, TimeoutError, OSError, ValueError, KeyError) as exc:
            logging.warning("Postcode lookup failed for %s: %s", postcode, exc)
        return None

    def _lookup_place(self, community, authority, *, strict_authority=False):
        """Resolve a community via places_cache or postcodes.io places API filtered by authority."""
        cache_k = f"{normalise_key(authority)}::{normalise_key(community)}"
        cached = self.places_cache.get(cache_k)
        if (self._documented(cached, self.get_bbox(authority))
                and (not strict_authority or cached.get('matched_authority') == authority)):
            return cached

        q = urllib.parse.quote(community)
        url = f"https://api.postcodes.io/places?q={q}&limit=100"
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'LibrariesHacked-Data/1.0'})
            with urllib.request.urlopen(req, timeout=5) as res:
                data = json.loads(res.read().decode('utf-8'))
                results = data.get('result', [])
                matches = [r for r in results
                           if normalise_key(community) in {
                               normalise_key(r.get('name_1', '')), normalise_key(r.get('name_2', ''))}
                           and self.is_in_bbox(r.get('latitude'), r.get('longitude'), self.get_bbox(authority))]
                authority_matches = [r for r in matches
                                     if normalise_key(authority) in (
                                         normalise_key(r.get('county_unitary', '')),
                                         normalise_key(r.get('district_borough', '')))]
                matches = authority_matches or (matches if not strict_authority and self.get_bbox(authority) else [])
                match = matches[0] if len(matches) == 1 else None

                if match:
                    geo = {
                        'geox': round(match['longitude'], 5),
                        'geoy': round(match['latitude'], 5),
                        'postcode': '',
                        'source': 'place_api',
                        'source_url': url,
                        'accuracy': 'community'
                    }
                    bounds = ('eastings', 'northings', 'min_eastings', 'min_northings',
                              'max_eastings', 'max_northings')
                    if all(match.get(field) is not None for field in bounds):
                        east, north, min_east, min_north, max_east, max_north = (
                            float(match[field]) for field in bounds)
                        if not (all(math.isfinite(value) for value in
                                    (east, north, min_east, min_north, max_east, max_north))
                                and min_east <= east <= max_east and min_north <= north <= max_north):
                            raise ValueError('Place has invalid bounds')
                        geo['estimated_radius_m'] = max(1000, math.ceil(max(
                            math.hypot(x - east, y - north)
                            for x in (min_east, max_east) for y in (min_north, max_north))))
                    if authority_matches:
                        geo['matched_authority'] = authority
                    self.places_cache[cache_k] = geo
                    return geo
        except (urllib.error.URLError, TimeoutError, OSError, ValueError, KeyError, TypeError) as exc:
            if strict_authority:
                raise RuntimeError(f'Place lookup failed for {authority} / {community}: {exc}') from exc
            logging.warning("Place lookup failed for %s / %s: %s", authority, community, exc)
        return None

    def _lookup_nominatim(self, stop, community, authority):
        """Geocode a stop via OpenStreetMap Nominatim and return coordinates dict or None."""
        query_str = f"{stop}, {community}, {authority}, UK".strip(', ')
        q = urllib.parse.quote(query_str)
        url = f"https://nominatim.openstreetmap.org/search?q={q}&format=json&limit=1"
        try:
            data = self._nominatim_request(url)
            if data:
                display_parts = data[0].get('display_name', '').split(',')
                name = data[0].get('name') or display_parts[0]
                if (normalise_key(name) != normalise_key(stop)
                        or normalise_key(community) not in
                        {normalise_key(part) for part in display_parts[1:]}):
                    return None
                osm_type = data[0].get('osm_type')
                osm_id = data[0].get('osm_id')
                if osm_type not in ('node', 'way', 'relation') or not osm_id:
                    raise ValueError('Nominatim result has no OpenStreetMap object reference')
                return {
                    'geox': round(float(data[0]['lon']), 5),
                    'geoy': round(float(data[0]['lat']), 5),
                    'postcode': '',
                    'source': 'osm_search',
                    'source_url': f'https://www.openstreetmap.org/{osm_type}/{osm_id}',
                    'accuracy': 'community' if data[0].get('class') == 'place' else 'street'
                }
        except (urllib.error.URLError, TimeoutError, OSError, ValueError, KeyError, TypeError) as exc:
            logging.warning("OpenStreetMap lookup failed for %s / %s / %s: %s", authority, community, stop, exc)
        return None

    def _nominatim_request(self, url):
        delay = Geocoder._next_nominatim_request - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        Geocoder._next_nominatim_request = time.monotonic() + 1
        req = urllib.request.Request(url, headers={
            'User-Agent': 'LibrariesHacked-DataPipeline/1.0', 'Accept-Language': 'en,gd'})
        with urllib.request.urlopen(req, timeout=5) as res:
            return json.loads(res.read().decode('utf-8'))

    def _lookup_osm_places(self, community, authority):
        """Return all exact named settlements in the authority, without choosing between them."""
        if not hasattr(self, '_osm_place_results'):
            self._osm_place_results = {}
        key = (community, authority)
        if key in self._osm_place_results:
            return self._osm_place_results[key]
        cache_key = f"osm_candidates_v2::{normalise_key(authority)}::{normalise_key(community)}"
        cached = self.places_cache.get(cache_key)
        if (isinstance(cached, dict) and isinstance(cached.get('candidates'), list)
                and cached.get('source_url') and all(
                    self._documented(place, self.get_bbox(authority)) for place in cached['candidates'])):
            self._osm_place_results[key] = cached['candidates']
            return cached['candidates']
        query = urllib.parse.urlencode({
            'q': f'{community}, {authority}, United Kingdom', 'format': 'jsonv2',
            'addressdetails': 1, 'limit': 50,
        })
        try:
            results = self._nominatim_request(f'https://nominatim.openstreetmap.org/search?{query}')
            if len(results) >= 50:
                logging.warning("OpenStreetMap place search returned too many results for %s / %s",
                                authority, community)
                return []
            matches = []
            for result in results:
                settlement = (result.get('category') == 'place'
                              and result.get('type') in ('city', 'town', 'village', 'hamlet',
                                                         'isolated_dwelling', 'locality', 'suburb',
                                                         'neighbourhood'))
                area = ((result.get('category') == 'natural'
                         and result.get('type') in ('valley', 'cape', 'bay', 'peninsula'))
                        or (result.get('category') == 'place'
                            and result.get('type') in ('island', 'islet')))
                if (normalise_key(result.get('name', '')) != normalise_key(community)
                        or not (settlement or area)
                        or normalise_key(result.get('address', {}).get('county', '')) != normalise_key(authority)
                        or not self.is_in_bbox(result.get('lat'), result.get('lon'), self.get_bbox(authority))):
                    continue
                osm_type, osm_id = result.get('osm_type'), result.get('osm_id')
                if osm_type not in ('node', 'way', 'relation') or not osm_id:
                    raise ValueError('Nominatim place has no OpenStreetMap object reference')
                place = {
                    'geox': round(float(result['lon']), 5),
                    'geoy': round(float(result['lat']), 5),
                    'source': 'osm_area' if area else 'osm_settlement',
                    'source_url': f'https://www.openstreetmap.org/{osm_type}/{osm_id}',
                    'accuracy': 'community',
                }
                if area:
                    bounds = result.get('boundingbox')
                    radius = 10000
                    if bounds is not None:
                        south, north, west, east = map(float, bounds)
                        lat, lon = float(result['lat']), float(result['lon'])
                        if not (south <= lat <= north and west <= lon <= east):
                            raise ValueError('OpenStreetMap area has invalid bounds')
                        radius = max(radius, math.ceil(1000 * max(
                            haversine_km(lon, lat, x, y)
                            for x in (west, east) for y in (south, north))))
                    place['estimated_radius_m'] = radius
                if not any((old['geox'], old['geoy']) == (place['geox'], place['geoy']) for old in matches):
                    matches.append(place)
            self._osm_place_results[key] = matches
            self.places_cache[cache_key] = {
                'source_url': f'https://nominatim.openstreetmap.org/search?{query}',
                'candidates': matches,
            }
            return matches
        except (urllib.error.URLError, TimeoutError, OSError, ValueError, KeyError, TypeError) as exc:
            raise RuntimeError(f'OpenStreetMap place lookup failed for {authority} / {community}: {exc}') from exc
