import unittest
import csv
import json
import os
import tempfile
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock, patch

from scripts.combine import coordinate_provenance, count_route_omissions, determine_accuracy, evidence_key
from scripts._common import cached_reviewed_location
from scripts.geocoder import Geocoder
from scripts import bath_and_north_east_somerset, cambridgeshire, leicestershire, midlothian, north_lincolnshire, perth_and_kinross, shropshire, upgrade_coordinates, wiltshire, york


class LocationAccuracyTests(unittest.TestCase):
    def setUp(self):
        self.row = {
            'local_authority': 'Test Council', 'community': 'Example',
            'stop': 'Village Hall', 'geox': '-2.12345', 'geoy': '55.12345',
            'postcode': '',
        }
        self.key = 'testcouncil::example::villagehall'

    def test_cambridgeshire_live_refresh_uses_public_token(self):
        with tempfile.TemporaryDirectory() as directory:
            response = MagicMock()
            response.json.return_value = {
                'totalCount': 1,
                'items': [{'sys': {'id': '1', 'versionStatus': 'published'}}],
            }
            with (patch.object(cambridgeshire, 'RAW_DIR', Path(directory)),
                  patch.dict(os.environ, {}, clear=True),
                  patch.object(cambridgeshire.requests, 'get', return_value=response) as request):
                self.assertEqual(len(cambridgeshire.download_raw_entries()), 1)
                self.assertTrue(request.call_args.kwargs['headers']['accessToken'])

    def test_manual_pin_only_applies_to_its_own_coordinates(self):
        pin = {'geox': -2.12345, 'geoy': 55.12345, 'accuracy': 'street', 'estimated_radius_m': 300}
        self.assertEqual(determine_accuracy(self.row, {self.key: pin})[:2],
                         ('street', 'manual_verified'))
        pin['geox'] = -2.2
        self.assertEqual(determine_accuracy(self.row, {self.key: pin})[:2],
                         ('community', 'unverified_coordinates'))

    def test_coordinate_source_requires_matching_documented_reference(self):
        ref = {'geox': -2.12345, 'geoy': 55.12345, 'source': 'postcode_api',
               'source_url': 'https://api.postcodes.io/postcodes/EX11AA'}
        self.assertEqual(coordinate_provenance(self.row, {}, {self.key: ref}),
                         ('postcode_api', ref['source_url']))
        ref['geox'] = -2.2
        self.assertEqual(coordinate_provenance(self.row, {}, {self.key: ref}),
                         ('source_review_pending', ''))
        ref['geox'] = -2.12345
        del ref['source_url']
        self.assertEqual(coordinate_provenance(self.row, {}, {self.key: ref}),
                         ('source_review_pending', ''))

    def test_distinct_postcodes_keep_matching_evidence_for_both_coordinates(self):
        geocoder = Geocoder.__new__(Geocoder)
        geocoder.bboxes, geocoder.reference_stops, geocoder._council_points = {}, {}, {}
        geocoder.remember_stop('Test Council', 'Example', 'Village Hall', -2.12345, 55.12345,
                               'AB1 2CD', 'postcode_api', 'https://api.postcodes.io/postcodes/AB12CD',
                               'postcode')
        geocoder.remember_stop('Test Council', 'Example', 'Village Hall', -2.2, 55.2,
                               'AB1 2EF', 'postcode_api', 'https://api.postcodes.io/postcodes/AB12EF',
                               'postcode')
        old = self.row
        current = {**old, 'geox': '-2.2', 'geoy': '55.2'}
        self.assertEqual(coordinate_provenance(old, {}, geocoder.reference_stops),
                         ('postcode_api', 'https://api.postcodes.io/postcodes/AB12CD'))
        self.assertEqual(coordinate_provenance(current, {}, geocoder.reference_stops),
                         ('postcode_api', 'https://api.postcodes.io/postcodes/AB12EF'))
        self.assertEqual(determine_accuracy(old, {}, geocoder.reference_stops)[:2],
                         ('postcode', 'postcode_centroid'))

    def test_postcode_evidence_remains_distinct_when_centroids_coincide(self):
        geocoder = Geocoder.__new__(Geocoder)
        geocoder.bboxes, geocoder.reference_stops, geocoder._council_points = {}, {}, {}
        for postcode in ('AB1 2CD', 'AB1 2EF'):
            geocoder.remember_stop('Test Council', 'Example', 'Village Hall', -2.12345, 55.12345,
                                   postcode, 'postcode_api',
                                   f"https://api.postcodes.io/postcodes/{postcode.replace(' ', '')}", 'postcode')
        row = {**self.row, 'postcode': 'AB1 2CD'}
        self.assertEqual(coordinate_provenance(row, {}, geocoder.reference_stops),
                         ('postcode_api', 'https://api.postcodes.io/postcodes/AB12CD'))
        geocoder.reference_stops[self.key] = {
            'geox': -2.12345, 'geoy': 55.12345, 'source': 'council_gis',
            'source_url': 'https://example.org/council-map',
        }
        self.assertEqual(coordinate_provenance(row, {}, geocoder.reference_stops),
                         ('council_gis', 'https://example.org/council-map'))

    def test_coordinate_source_distinguishes_overrides_and_unlocated_stops(self):
        pin = {'geox': -2.12345, 'geoy': 55.12345, 'source_reference': 'https://example.org/map'}
        self.assertEqual(coordinate_provenance(self.row, {self.key: pin}, {}),
                         ('manual_override', 'https://example.org/map'))
        self.row['geox'] = self.row['geoy'] = ''
        self.assertEqual(coordinate_provenance(self.row, {}, {}), ('unlocated', ''))

    def test_reviewed_override_is_credited_before_council_map(self):
        pin = {'geox': -2.12345, 'geoy': 55.12345, 'accuracy': 'street', 'estimated_radius_m': 300}
        self.assertEqual(determine_accuracy(self.row, {self.key: pin},
                                            gis_verified={evidence_key(self.row)})[:2],
                         ('street', 'manual_verified'))

    def test_geocoder_prefers_override_then_documented_council_data(self):
        geocoder = Geocoder.__new__(Geocoder)
        geocoder.bboxes = {}
        geocoder.manual_pins = {self.key: {'geox': -2.2, 'geoy': 55.2, 'accuracy': 'street',
                                          'source_reference': 'https://example.org/map'}}
        geocoder.reference_stops = {self.key: {
            'geox': -2.12345, 'geoy': 55.12345,
            'source': 'council_gis', 'source_url': 'raw/council/map.kml',
        }}
        result = geocoder.resolve('Test Council', 'Example', 'Village Hall')
        self.assertEqual((result['geox'], result['geoy'], result['source']),
                         (-2.2, 55.2, 'manual_override'))
        geocoder.manual_pins = {}
        result = geocoder.resolve('Test Council', 'Example', 'Village Hall')
        self.assertEqual((result['geox'], result['geoy'], result['source']),
                         (-2.12345, 55.12345, 'ref_cache:council_gis'))

    def test_geocoder_improves_documented_cache_and_reuses_it_on_lookup_failure(self):
        geocoder = Geocoder.__new__(Geocoder)
        geocoder.bboxes, geocoder.manual_pins = {}, {}
        geocoder.reference_stops = {self.key: {
            'geox': -2.2, 'geoy': 55.2, 'source': 'osm_settlement',
            'source_url': 'https://www.openstreetmap.org/node/1', 'accuracy': 'community',
        }}
        postcode = {'geox': -2.1, 'geoy': 55.1, 'postcode': 'AB1 2CD',
                    'source': 'postcode_api', 'source_url': 'https://api.postcodes.io/postcodes/AB12CD',
                    'accuracy': 'postcode'}
        with (patch.object(geocoder, '_lookup_postcode', return_value=postcode) as lookup,
              patch.object(geocoder, '_lookup_nominatim', return_value=None)):
            result = geocoder.resolve('Test Council', 'Example', 'Village Hall', postcode='AB1 2CD')
            self.assertEqual((result['geox'], result['source']), (-2.1, 'postcode_api'))
            self.assertEqual(geocoder.reference_stops[self.key]['source_url'], postcode['source_url'])
            geocoder.resolve('Test Council', 'Example', 'Village Hall', postcode='AB1 2CD')
            lookup.assert_called_once()
        geocoder._postcode_results = {}
        with (patch.object(geocoder, '_lookup_postcode', return_value=None),
              patch.object(geocoder, '_lookup_nominatim', return_value=None)):
            result = geocoder.resolve('Test Council', 'Example', 'Village Hall', postcode='AB1 2EF')
            self.assertEqual((result['geox'], result['source']), (-2.1, 'ref_cache:postcode_api'))

    def test_geocoder_rejects_unsourced_cached_coordinates(self):
        geocoder = Geocoder.__new__(Geocoder)
        geocoder.bboxes, geocoder.manual_pins, geocoder.places_cache = {}, {}, {}
        geocoder.reference_stops = {self.key: {'geox': -2.2, 'geoy': 55.2, 'source': 'place_api'}}
        with (patch.object(geocoder, '_lookup_nominatim', return_value=None),
              patch.object(geocoder, '_lookup_place', return_value=None)):
            result = geocoder.resolve('Test Council', 'Example', 'Village Hall')
        self.assertEqual((result['geox'], result['geoy'], result['source']), ('', '', 'none'))

    def test_area_lookup_uses_a_unique_place_not_an_unrelated_named_stop(self):
        geocoder = Geocoder.__new__(Geocoder)
        geocoder.bboxes, geocoder.manual_pins, geocoder.reference_stops = {}, {}, {}
        geocoder._council_points = {}
        place = {'geox': -2.1, 'geoy': 55.1, 'source': 'place_api',
                 'source_url': 'https://api.postcodes.io/places?q=Example',
                 'accuracy': 'community'}
        with (patch.object(geocoder, '_lookup_nominatim') as nominatim,
              patch.object(geocoder, '_lookup_place', return_value=place)):
            result = geocoder.resolve('Test Council', 'Example', 'Example', area_only=True)
        self.assertEqual((result['source'], result['accuracy']), ('place_api', 'community'))
        self.assertEqual(geocoder.reference_stops['testcouncil::example::example']['source_url'],
                         place['source_url'])
        nominatim.assert_not_called()

    def test_area_lookup_does_not_reuse_cached_named_feature(self):
        geocoder = Geocoder.__new__(Geocoder)
        geocoder.bboxes, geocoder.manual_pins = {}, {}
        geocoder.reference_stops = {
            'testcouncil::example::example': {
                'geox': -2.0, 'geoy': 55.0, 'source': 'osm_search',
                'source_url': 'https://www.openstreetmap.org/node/1', 'accuracy': 'street'
            }
        }
        geocoder._council_points = {}
        place = {'geox': -2.1, 'geoy': 55.1, 'source': 'place_api',
                 'source_url': 'https://api.postcodes.io/places?q=Example',
                 'accuracy': 'community'}
        with (patch.object(geocoder, '_lookup_nominatim') as nominatim,
              patch.object(geocoder, '_lookup_place', return_value=place)):
            result = geocoder.resolve('Test Council', 'Example', 'Example', area_only=True)
        self.assertEqual((result['geox'], result['geoy']), (-2.1, 55.1))
        nominatim.assert_not_called()

    def test_geocoder_records_source_without_aliases(self):
        geocoder = Geocoder.__new__(Geocoder)
        geocoder.bboxes, geocoder.manual_pins, geocoder.reference_stops = {}, {}, {}
        geocoder._council_points = {}
        with self.assertRaisesRegex(ValueError, 'unsourced'):
            geocoder.remember_stop('Test Council', 'Example', 'Village Hall', -2.1, 55.1)
        geocoder.remember_stop('Test Council', 'Example', 'Village Hall', -2.1, 55.1,
                               source='council_gis', source_url='https://council.example/map')
        self.assertEqual(set(geocoder.reference_stops), {self.key})
        with self.assertRaisesRegex(ValueError, 'Cannot replace council'):
            geocoder.remember_stop('Test Council', 'Example', 'Village Hall', -2.2, 55.2,
                                   source='postcode_api', source_url='https://example.org/postcode')
        with self.assertRaisesRegex(ValueError, 'Conflicting council coordinates'):
            geocoder.remember_stop('Test Council', 'Example', 'Village Hall', -2.2, 55.2,
                                   source='council_gis', source_url='https://council.example/map')

    def test_postcode_cache_can_be_improved_or_reused(self):
        geocoder = Geocoder.__new__(Geocoder)
        geocoder.bboxes, geocoder.manual_pins = {}, {}
        geocoder.reference_stops = {self.key: {
            'geox': -2.1, 'geoy': 55.1, 'postcode': 'AB1 2CD',
            'source': 'postcode_api', 'source_url': 'https://api.postcodes.io/postcodes/AB12CD',
        }}
        osm = {'geox': -2.2, 'geoy': 55.2, 'source': 'osm_search', 'accuracy': 'street',
               'source_url': 'https://www.openstreetmap.org/way/1'}
        with (patch.object(geocoder, '_lookup_postcode') as postcode_lookup,
              patch.object(geocoder, '_lookup_nominatim', return_value=None)):
            result = geocoder.resolve('Test Council', 'Example', 'Village Hall', postcode='AB1 2CD')
            self.assertEqual(result['source'], 'ref_cache:postcode_api')
            postcode_lookup.assert_not_called()
        geocoder._nominatim_results = {}
        with patch.object(geocoder, '_lookup_nominatim', return_value=osm):
            result = geocoder.resolve('Test Council', 'Example', 'Village Hall', postcode='AB1 2CD')
            self.assertEqual(result['source'], 'osm_search')
            self.assertEqual(geocoder.reference_stops[self.key]['source_url'], osm['source_url'])

    def test_batch_postcodes_reuse_documented_cache_and_record_each_stop(self):
        geocoder = Geocoder.__new__(Geocoder)
        geocoder.bboxes, geocoder.manual_pins, geocoder._postcode_results = {}, {}, {}
        geocoder.reference_stops = {self.key: {
            'geox': -2.1, 'geoy': 55.1, 'postcode': 'AB1 2CD',
            'source': 'postcode_api', 'source_url': 'https://api.postcodes.io/postcodes/AB12CD',
        }}
        with patch('_common.batch_lookup_postcodes', return_value={'AB1 2EF': (55.2, -2.2)}) as lookup:
            geocoder.prime_postcodes(['AB12CD', 'AB1 2EF', 'AB1 2EF'])
            self.assertEqual(set(lookup.call_args.args[0]), {'AB1 2EF'})
        resolved = geocoder.resolve('Test Council', 'Example', 'Other Hall', postcode='AB12EF')
        self.assertEqual((resolved['geox'], resolved['geoy']), (-2.2, 55.2))
        self.assertEqual(geocoder.reference_stops['testcouncil::example::otherhall']['source_url'],
                         'https://api.postcodes.io/postcodes/AB12EF')

    def test_nominatim_rejects_a_same_name_outside_the_community(self):
        geocoder = Geocoder.__new__(Geocoder)
        result = {'name': 'Village Hall', 'display_name': 'Village Hall, Other Village, Test Council',
                  'osm_type': 'node', 'osm_id': 1, 'lat': '55.1', 'lon': '-2.1'}
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps([result]).encode()
        with (patch('urllib.request.urlopen', return_value=response),
              patch.object(Geocoder, '_next_nominatim_request', 0)):
            self.assertIsNone(geocoder._lookup_nominatim('Village Hall', 'Example', 'Test Council'))
            result['display_name'] = 'Village Hall, Example, Test Council'
            response.__enter__.return_value.read.return_value = json.dumps([result]).encode()
            with patch('time.sleep'):
                self.assertEqual(geocoder._lookup_nominatim('Village Hall', 'Example', 'Test Council')['source_url'],
                                 'https://www.openstreetmap.org/node/1')

    def test_ambiguous_place_search_does_not_choose_first_result(self):
        geocoder = Geocoder.__new__(Geocoder)
        geocoder.bboxes, geocoder.places_cache = {}, {}
        results = [{'name_1': 'Example', 'county_unitary': 'Test Council',
                    'latitude': 55.1, 'longitude': -2.1},
                   {'name_1': 'Example', 'county_unitary': 'Test Council',
                    'latitude': 55.2, 'longitude': -2.2}]
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({'result': results}).encode()
        with patch('urllib.request.urlopen', return_value=response):
            self.assertIsNone(geocoder._lookup_place('Example', 'Test Council'))

    def test_place_search_matches_bilingual_names_and_rejects_another_authority(self):
        geocoder = Geocoder.__new__(Geocoder)
        geocoder.bboxes, geocoder.places_cache = {'highland': {
            'min_lat': 55, 'max_lat': 59, 'min_lon': -7, 'max_lon': -3}}, {}
        response = MagicMock()
        results = [{'name_1': 'Diuranais', 'name_2': 'Durness', 'county_unitary': 'Highland',
                    'latitude': 58.56875, 'longitude': -4.74761}]
        response.__enter__.return_value.read.return_value = json.dumps({'result': results}).encode()
        with patch('urllib.request.urlopen', return_value=response):
            place = geocoder._lookup_place('Durness', 'Highland', strict_authority=True)
            self.assertEqual((place['geox'], place['geoy']), (-4.74761, 58.56875))
            results[0]['county_unitary'] = 'Another Council'
            response.__enter__.return_value.read.return_value = json.dumps({'result': results}).encode()
            geocoder.places_cache = {}
            self.assertIsNone(geocoder._lookup_place('Durness', 'Highland', strict_authority=True))

    def test_place_search_considers_both_names_when_checking_ambiguity(self):
        geocoder = Geocoder.__new__(Geocoder)
        geocoder.bboxes, geocoder.places_cache = {}, {}
        results = [{'name_1': 'Midtown', 'county_unitary': 'Highland',
                    'latitude': 58.5, 'longitude': -4.4},
                   {'name_1': 'Blair', 'name_2': 'Midtown', 'county_unitary': 'Highland',
                    'latitude': 57.8, 'longitude': -5.7}]
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({'result': results}).encode()
        with patch('urllib.request.urlopen', return_value=response):
            self.assertIsNone(geocoder._lookup_place('Midtown', 'Highland', strict_authority=True))

    def test_place_bounds_are_recorded_in_the_stop_accuracy(self):
        geocoder = Geocoder.__new__(Geocoder)
        geocoder.bboxes, geocoder.manual_pins, geocoder.places_cache, geocoder.reference_stops = {}, {}, {}, {}
        geocoder._council_points = {}
        result = {'name_1': 'Example', 'county_unitary': 'Test Council',
                  'latitude': 55.1, 'longitude': -2.1,
                  'eastings': 10000, 'northings': 10000, 'min_eastings': 8000, 'max_eastings': 11000,
                  'min_northings': 9000, 'max_northings': 10000}
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({'result': [result]}).encode()
        with patch('urllib.request.urlopen', return_value=response):
            place = geocoder.resolve('Test Council', 'Example', 'Example', area_only=True)
        radius = place['estimated_radius_m']
        self.assertEqual(radius, 2237)
        row = {**self.row, 'stop': 'Example', 'geox': '-2.1', 'geoy': '55.1'}
        self.assertEqual(determine_accuracy(row, {}, geocoder.reference_stops)[:3],
                         ('community', 'settlement_centroid', radius))

    def test_highland_community_fallback_records_wider_uncertainty(self):
        geocoder = Geocoder.__new__(Geocoder)
        geocoder.bboxes, geocoder.manual_pins, geocoder.places_cache, geocoder.reference_stops = {}, {}, {}, {}
        geocoder._council_points = {}
        place = {'geox': -4.7, 'geoy': 58.5, 'source': 'place_api',
                 'source_url': 'https://api.postcodes.io/places?q=Durness',
                 'accuracy': 'community', 'estimated_radius_m': 1200}
        with patch.object(geocoder, '_lookup_place', return_value=place):
            first = geocoder.resolve('Highland', 'Durness School', 'Durness School',
                                     lookup_community='Durness', area_only=True, strict_authority=True)
            cached = geocoder.resolve('Highland', 'Durness School', 'Durness School',
                                      lookup_community='Durness', area_only=True, strict_authority=True)
        self.assertEqual(first['estimated_radius_m'], 10000)
        self.assertEqual(cached['estimated_radius_m'], 10000)

    def test_osm_place_search_returns_all_exact_highland_settlements(self):
        geocoder = Geocoder.__new__(Geocoder)
        geocoder.bboxes, geocoder.places_cache = {}, {}
        results = [
            {'name': 'Glenelg', 'category': 'place', 'type': 'village', 'osm_type': 'node', 'osm_id': 1,
             'lat': '57.2', 'lon': '-5.6', 'address': {'county': 'Highland'}},
            {'name': 'Glenelg', 'category': 'place', 'type': 'isolated_dwelling', 'osm_type': 'node',
             'osm_id': 2, 'lat': '58.0', 'lon': '-4.1', 'address': {'county': 'Highland'}},
            {'name': 'Glenelg', 'category': 'highway', 'type': 'bus_stop', 'osm_type': 'node', 'osm_id': 3,
             'lat': '58.0', 'lon': '-4.1', 'address': {'county': 'Highland'}},
        ]
        with patch.object(geocoder, '_nominatim_request', return_value=results) as request:
            places = geocoder._lookup_osm_places('Glenelg', 'Highland')
            self.assertEqual([p['source_url'] for p in places],
                             ['https://www.openstreetmap.org/node/1', 'https://www.openstreetmap.org/node/2'])
            self.assertEqual(geocoder._lookup_osm_places('Glenelg', 'Highland'), places)
            request.assert_called_once()

    def test_osm_place_search_can_use_a_named_geographic_area(self):
        geocoder = Geocoder.__new__(Geocoder)
        geocoder.bboxes, geocoder.places_cache = {}, {}
        results = [{'name': 'Strathy Point', 'category': 'natural', 'type': 'cape',
                    'osm_type': 'node', 'osm_id': 5, 'lat': '58.6', 'lon': '-4.0',
                    'address': {'county': 'Highland'}}]
        with patch.object(geocoder, '_nominatim_request', return_value=results):
            place = geocoder._lookup_osm_places('Strathy Point', 'Highland')[0]
        self.assertEqual((place['source'], place['estimated_radius_m']), ('osm_area', 10000))

    def test_osm_island_radius_covers_its_bounding_box(self):
        geocoder = Geocoder.__new__(Geocoder)
        geocoder.bboxes = {}
        geocoder.places_cache = {'osm_candidates::highland::raasay': {
            'source_url': 'https://example.org/old-index', 'candidates': []}}
        results = [{'name': 'Raasay', 'category': 'place', 'type': 'island',
                    'osm_type': 'relation', 'osm_id': 5, 'lat': '57.41', 'lon': '-6.05',
                    'boundingbox': ['57.30', '57.52', '-6.09', '-5.97'],
                    'address': {'county': 'Highland'}}]
        with patch.object(geocoder, '_nominatim_request', return_value=results):
            place = geocoder._lookup_osm_places('Raasay', 'Highland')[0]
        self.assertEqual(place['source'], 'osm_area')
        self.assertGreater(place['estimated_radius_m'], 12000)

    def test_osm_place_accuracy_is_not_promoted_to_landmark(self):
        ref = {'geox': -2.12345, 'geoy': 55.12345, 'source': 'osm_search',
               'accuracy': 'community', 'source_url': 'https://www.openstreetmap.org/node/1'}
        self.assertEqual(determine_accuracy(self.row, {}, {self.key: ref})[:2],
                         ('community', 'osm_settlement'))

    def test_wiltshire_council_location_is_sourced_but_override_takes_priority(self):
        geocoder = Geocoder.__new__(Geocoder)
        geocoder.bboxes, geocoder.reference_stops = {}, {}
        geocoder._council_points = {}
        key = 'wiltshire::example::hall'
        geocoder.manual_pins = {key: {'geox': -2.3, 'geoy': 51.3, 'accuracy': 'street',
                                      'source_reference': 'https://example.org/review'}}
        stop = {'stop_id': '123', 'community': 'Example', 'stop': 'Hall', 'address': 'Hall'}
        self.assertEqual(wiltshire.locate_stop(geocoder, stop, {'123': (51.2, -2.2)}, {}),
                         (51.3, -2.3, ''))
        self.assertIn('stopId=123', geocoder.reference_stops[key]['source_url'])
        geocoder.manual_pins = {}
        self.assertEqual(wiltshire.locate_stop(geocoder, stop, {}, {}), (51.2, -2.2, ''))

    def test_wiltshire_rejects_out_of_bounds_council_point_and_cache(self):
        stop = {'stop_id': '199', 'community': 'Example', 'stop': 'Hall', 'address': 'Hall'}
        geocoder = MagicMock()
        geocoder.resolve.return_value = {}
        with self.assertLogs(level='WARNING'):
            self.assertEqual(wiltshire.locate_stop(geocoder, stop, {'199': (61.86716, -1.74399)}, {}),
                             ('', '', ''))
        geocoder.remember_stop.assert_not_called()
        entry = {'geox': -1.74399, 'geoy': 61.86716, 'source': 'council_gis',
                 'source_url': 'https://council.example/stop'}
        self.assertFalse(Geocoder.__new__(Geocoder)._documented(entry, None))

    def test_shropshire_rejects_incomplete_feature_response(self):
        count, data = MagicMock(), MagicMock()
        count.json.return_value = {'count': 2}
        data.json.return_value = {'features': [{'attributes': {'OBJECTID': 1}}]}
        with tempfile.TemporaryDirectory() as temp:
            with (patch.object(shropshire, 'RAW_DIR', Path(temp)),
                  patch.object(shropshire.requests, 'get', side_effect=[count, data])):
                with self.assertRaisesRegex(ValueError, 'incomplete feature set'):
                    shropshire.download_raw_arcgis_data()
            self.assertFalse((Path(temp) / 'stops.json').exists())

    def test_banes_map_matches_stop_name_and_rejects_ambiguous_points(self):
        kml = '''<kml xmlns="http://www.opengis.net/kml/2.2"><Document>
        <Placemark><name>Hall</name><description>9.00-9.30am Monday</description>
        <Point><coordinates>-2.1,51.1</coordinates></Point></Placemark>
        <Placemark><name>Other</name><description>9.00-9.30am Monday</description>
        <Point><coordinates>-2.2,51.2</coordinates></Point></Placemark>
        <Placemark><name>Other</name><description>9.00-9.30am Monday</description>
        <Point><coordinates>-2.3,51.3</coordinates></Point></Placemark>
        </Document></kml>'''
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'map.kml'
            path.write_text(kml)
            with patch.object(bath_and_north_east_somerset, 'KML_RAW', path):
                locations = bath_and_north_east_somerset.load_official_kml_coords()
        self.assertEqual(locations, {('hall', 'Monday', '09:00', '09:30'): ('-2.10000', '51.10000')})

    def test_york_council_map_requires_unique_complete_address(self):
        features = [
            {'attributes': {'ADDRESS': 'Skelton: Brecksfield'}, 'geometry': {'x': -1.13, 'y': 54.0}},
            {'attributes': {'ADDRESS': 'York: Hall'}, 'geometry': {'x': -1.1, 'y': 54.0}},
            {'attributes': {'ADDRESS': 'York: Hall'}, 'geometry': {'x': -1.2, 'y': 54.0}},
        ]
        self.assertEqual(york.council_map_stops({'features': features}),
                         {'skeltonbrecksfield': (-1.13, 54.0)})
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            york.council_map_stops({'features': features, 'exceededTransferLimit': True})

    def test_north_lincolnshire_map_ignores_comments_and_ambiguous_stops(self):
        script = '''var library={"type":"FeatureCollection","features":[
//{"type":"Feature","properties":{"name":"Old","addr":"Hall"},"geometry":{"type":"Point","coordinates":[-1,53]}},
{"type":"Feature","properties":{"name":"Example","addr":"Hall"},"geometry":{"type":"Point","coordinates":[-1,53]}},
{"type":"Feature","properties":{"name":"Example","addr":"Road"},"geometry":{"type":"Point","coordinates":[-1,53]}},
{"type":"Feature","properties":{"name":"Example","addr":"Road"},"geometry":{"type":"Point","coordinates":[-2,53]}},
]};'''
        self.assertEqual(north_lincolnshire.parse_council_map(script),
                         {('example', 'hall'): (-1.0, 53.0)})

    def test_council_parsers_resolve_locations_through_shared_geocoder(self):
        geocoder = MagicMock()
        geocoder.resolve.return_value = {'geox': -2.3, 'geoy': 52.3, 'postcode': ''}
        cambs = {'addressCity': 'Example', 'addressLine1': 'Hall',
                 'arrivalTime': '09:00', 'departureTime': '09:30',
                 'dayOfTheWeek': 'Monday', 'weekOfTheMonth': ['1st'], 'frequency': 'Monthly',
                 'location': {'lon': -0.1, 'lat': 52.1}}
        shrops = {'features': [{'attributes': {'Place': 'Example; Hall', 'Date1': 1767600000000,
                                             'From_': '09:00', 'To': '09:30'},
                                'geometry': {'x': -2.1, 'y': 52.1}}]}
        with patch.object(cambridgeshire, 'Geocoder', return_value=geocoder):
            cambridge_row = cambridgeshire.parse_cambridgeshire_items([cambs])[0]
        with patch.object(shropshire, 'Geocoder', return_value=geocoder):
            shropshire_row = shropshire.parse_shropshire_features(shrops)[0]
        for row in (cambridge_row, shropshire_row):
            self.assertEqual((row['GeoX'], row['GeoY']), (-2.3, 52.3))
        self.assertEqual(geocoder.remember_stop.call_count, 2)

    def test_cambridgeshire_keeps_conflicting_council_points_distinct(self):
        stops = [
            {'addressCity': 'Example', 'addressLine1': 'Hall', 'route': 'A',
             'arrivalTime': '09:00', 'departureTime': '09:30', 'dayOfTheWeek': ['Monday'],
             'weekOfTheMonth': ['1st'], 'frequency': 'Monthly', 'location': {'lon': -0.1, 'lat': 52.1}},
            {'addressCity': 'Example', 'addressLine1': 'Hall', 'route': 'B',
             'arrivalTime': '10:00', 'departureTime': '10:30', 'dayOfTheWeek': ['Monday'],
             'weekOfTheMonth': ['1st'], 'frequency': 'Monthly', 'location': {'lon': -0.2, 'lat': 52.1}},
        ]
        geocoder = MagicMock()
        geocoder.resolve.return_value = {'geox': -0.1, 'geoy': 52.1}
        issues = []
        with patch.object(cambridgeshire, 'Geocoder', return_value=geocoder):
            rows = cambridgeshire.parse_cambridgeshire_items(stops, issues=issues)
        self.assertEqual([row['Stop'] for row in rows], ['Hall (Route A, 09:00)', 'Hall (Route B, 10:00)'])
        self.assertEqual(len(issues), 2)
        self.assertNotEqual(geocoder.remember_stop.call_args_list[0].kwargs['stop'],
                            geocoder.remember_stop.call_args_list[1].kwargs['stop'])

    def test_only_matching_documented_council_reference_gets_council_credit(self):
        ref = {'geox': -2.12345, 'geoy': 55.12345,
               'source': 'council_gis', 'source_url': 'https://council.example/map'}
        self.assertEqual(determine_accuracy(self.row, {}, {self.key: ref})[:2],
                         ('exact', 'council_gis'))
        ref['geox'] = -2.2
        self.assertEqual(determine_accuracy(self.row, {}, {self.key: ref})[:2],
                         ('community', 'unverified_coordinates'))
        ref['geox'] = -2.12345
        del ref['source_url']
        self.assertNotEqual(determine_accuracy(self.row, {}, {self.key: ref})[1], 'council_gis')

    def test_reference_location_must_match_the_record(self):
        ref = {'geox': -2.12345, 'geoy': 55.12345, 'source': 'osm_search',
               'source_url': 'https://www.openstreetmap.org/node/1'}
        self.assertEqual(determine_accuracy(self.row, {}, {self.key: ref})[:2],
                         ('landmark', 'osm_poi'))
        ref['geoy'] = 55.2
        self.assertEqual(determine_accuracy(self.row, {}, {self.key: ref})[:2],
                         ('community', 'unverified_coordinates'))

    def test_matching_reference_remains_usable_if_an_old_pin_differs(self):
        pin = {'geox': -2.2, 'geoy': 55.2}
        ref = {'geox': -2.12345, 'geoy': 55.12345, 'source': 'osm_settlement',
               'source_url': 'https://www.openstreetmap.org/node/1'}
        self.assertEqual(determine_accuracy(self.row, {self.key: pin}, {self.key: ref})[:2],
                         ('community', 'osm_settlement'))

    def test_explicit_road_approximation_is_not_a_station_landmark(self):
        self.row['stop'] = 'Station Road'
        key = 'testcouncil::example::stationroad'
        ref = {'geox': -2.12345, 'geoy': 55.12345,
               'source': 'osm_search', 'accuracy': 'street',
               'source_url': 'https://www.openstreetmap.org/way/1'}
        self.assertEqual(determine_accuracy(self.row, {}, {key: ref})[:2],
                         ('street', 'osm_street_approx'))

    def test_documented_named_landmark_does_not_require_a_keyword(self):
        self.row['stop'] = 'The Golden Cup'
        key = 'testcouncil::example::thegoldencup'
        ref = {'geox': -2.12345, 'geoy': 55.12345, 'source': 'osm_search',
               'accuracy': 'landmark', 'source_url': 'https://www.openstreetmap.org/node/1'}
        self.assertEqual(determine_accuracy(self.row, {}, {key: ref})[:2], ('landmark', 'osm_poi'))
        del ref['source_url']
        self.assertEqual(determine_accuracy(self.row, {}, {key: ref})[:2], ('community', 'source_review_pending'))

    def test_area_reference_preserves_its_broad_accuracy(self):
        ref = {'geox': -2.12345, 'geoy': 55.12345, 'source': 'osm_area',
               'accuracy': 'area', 'source_url': 'https://www.openstreetmap.org/relation/1',
               'estimated_radius_m': 8800}
        self.assertEqual(determine_accuracy(self.row, {}, {self.key: ref}),
                         ('community', 'osm_area', 8800, False))
        geocoder = Geocoder.__new__(Geocoder)
        geocoder.bboxes, geocoder.manual_pins, geocoder.reference_stops = {}, {}, {self.key: ref}
        with patch.object(geocoder, '_lookup_nominatim', return_value=None):
            self.assertEqual(geocoder.resolve('Test Council', 'Example', 'Village Hall')['accuracy'],
                             'community')
        self.assertEqual(cached_reviewed_location(
            {self.key: ref}, 'Test Council', 'Example', 'Village Hall'), ref)
        ref['estimated_radius_m'] = 5
        with self.assertRaisesRegex(ValueError, 'Invalid community location radius'):
            determine_accuracy(self.row, {}, {self.key: ref})

    def test_uncertain_council_map_reference_keeps_its_broad_accuracy(self):
        ref = {'geox': -2.12345, 'geoy': 55.12345, 'source': 'council_map_estimate',
               'source_url': 'https://council.example/map', 'estimated_radius_m': 8000}
        self.assertEqual(determine_accuracy(self.row, {}, {self.key: ref}),
                         ('community', 'council_map_estimate', 8000, False))
        self.assertEqual(cached_reviewed_location(
            {self.key: ref}, 'Test Council', 'Example', 'Village Hall'), ref)
        shared = {('Test Council', '-2.12345', '55.12345'): (5, 1)}
        self.assertEqual(determine_accuracy(self.row, {}, {self.key: ref}, shared_points=shared),
                         ('community', 'shared_fallback_point', 8000, False))

    def test_documented_community_reference_is_retained_and_graded(self):
        ref = {'geox': -2.12345, 'geoy': 55.12345, 'source': 'community_reference',
               'source_url': 'https://example.org/community', 'estimated_radius_m': 5000}
        self.assertEqual(cached_reviewed_location(
            {self.key: ref}, 'Test Council', 'Example', 'Village Hall'), ref)
        geocoder = Geocoder.__new__(Geocoder)
        geocoder.bboxes, geocoder.manual_pins, geocoder.reference_stops = {}, {}, {self.key: ref}
        with patch.object(geocoder, '_lookup_nominatim', return_value=None):
            self.assertEqual(geocoder.resolve('Test Council', 'Example', 'Village Hall')['accuracy'], 'community')
        self.assertEqual(determine_accuracy(self.row, {}, {self.key: ref}),
                         ('community', 'community_reference', 5000, False))

    def test_midlothian_refresh_retains_matching_and_uncertain_council_points(self):
        schedule = [
            ('Week 2', 'Thursday', 'Roslin', 'St Clair Mews', '16:45 - 17:30'),
            ('Week 1', 'Friday', 'Rosewell', 'Whitehill', '12:00 - 13:15'),
        ]
        references = {
            'midlothian::roslin::stclairmews': {
                'source': 'council_gis', 'source_url': 'https://council.example/map',
                'geox': -3.1, 'geoy': 55.8, 'arrival': '16:45', 'departure': '17:30',
            },
            'midlothian::rosewell::whitehill': {
                'source': 'council_map_estimate', 'source_url': 'https://council.example/map',
                'geox': -3.03, 'geoy': 55.88, 'estimated_radius_m': 8000,
            },
        }
        with tempfile.TemporaryDirectory() as temp:
            previous = os.getcwd()
            try:
                os.chdir(temp)
                Path('geocache').mkdir()
                Path('data').mkdir()
                Path('geocache/stops_reference.json').write_text(json.dumps(references))
                Path('services.csv').write_text(
                    'dataset_slug,local_authority_code,has_mobile_service,status,source_url,source_format,last_checked,last_updated,notes\n'
                    'midlothian,S12000019,Yes,Active Verified,,,,,\n'
                )
                report = MagicMock(valid=True)
                report.flatten.return_value = []
                geocoder = Geocoder.__new__(Geocoder)
                geocoder.bboxes, geocoder.manual_pins = {}, {}
                geocoder.reference_stops = references
                with (patch.object(midlothian, 'MIDLOTHIAN_SCHEDULE', schedule),
                      patch.object(midlothian, 'get_html', return_value=''),
                      patch.object(midlothian, 'Geocoder', return_value=geocoder),
                      patch.object(geocoder, '_lookup_nominatim', return_value=None),
                      patch.object(geocoder, 'save_caches'),
                      patch.object(midlothian, 'reverse_geocode_postcode', return_value=''),
                      patch.object(midlothian, 'Schema'),
                      patch.object(midlothian, 'Resource') as resource):
                    resource.return_value.validate.return_value = report
                    midlothian.main()
                with Path('data/midlothian.csv').open(newline='') as stream:
                    rows = list(csv.DictReader(stream))
                self.assertCountEqual([(r['stop'], r['geox'], r['geoy']) for r in rows],
                                      [('St Clair Mews', '-3.10000', '55.80000'),
                                       ('Whitehill', '-3.03000', '55.88000')])
                with Path('services.csv').open(newline='') as stream:
                    self.assertEqual(next(csv.DictReader(stream))['status'], 'Active Verified')
            finally:
                os.chdir(previous)

    def test_perth_refresh_uses_reviewed_stop_before_legacy_and_no_inferred_postcode(self):
        refs = {
            'perthandkinross::meiklour::monument': {
                'source': 'osm_settlement', 'source_url': 'https://www.openstreetmap.org/node/1',
                'geox': -3.37, 'geoy': 56.54,
            },
            'perthandkinross::monument::meiklour': {
                'geox': -3.9, 'geoy': 56.9, 'postcode': 'PH1 1AA',
            },
        }
        html = ('<h2>Tuesday</h2><h4>Mobile One Week 1</h4>'
                '<table><tr><td>Meiklour, Monument</td><td>10:00 - 10:30</td></tr></table>')
        with tempfile.TemporaryDirectory() as temp:
            previous = os.getcwd()
            try:
                os.chdir(temp)
                Path('geocache').mkdir()
                Path('geocache/stops_reference.json').write_text(json.dumps(refs))
                report = MagicMock(valid=True)
                report.flatten.return_value = []
                geocoder = Geocoder.__new__(Geocoder)
                geocoder.bboxes, geocoder.manual_pins, geocoder.reference_stops = {}, {}, refs
                with (patch.object(perth_and_kinross, 'get_html', return_value=html),
                      patch.object(perth_and_kinross, 'Geocoder', return_value=geocoder),
                      patch.object(geocoder, '_lookup_nominatim', return_value=None),
                      patch.object(geocoder, 'save_caches'),
                      patch.object(perth_and_kinross, 'create_mobile_library_file') as write,
                      patch.object(perth_and_kinross, 'reverse_geocode_postcode',
                                   side_effect=AssertionError('unexpected postcode lookup')),
                      patch.object(perth_and_kinross, 'Schema'),
                      patch.object(perth_and_kinross, 'Resource') as resource):
                    resource.return_value.validate.return_value = report
                    perth_and_kinross.main()
                row = write.call_args.args[1][0]
                self.assertEqual((row['GeoX'], row['GeoY'], row['Postcode']), (-3.37, 56.54, ''))
            finally:
                os.chdir(previous)

    def test_scrapers_only_use_references_with_reviewable_map_sources(self):
        ref = {'geox': -2.12345, 'geoy': 55.12345, 'source': 'osm_search'}
        self.assertIsNone(cached_reviewed_location(
            {self.key: ref}, 'Test Council', 'Example', 'Village Hall'))
        ref['source_url'] = 'https://www.openstreetmap.org/way/1'
        self.assertEqual(cached_reviewed_location(
            {self.key: ref}, 'Test Council', 'Example', 'Village Hall'), ref)

    def test_leicestershire_refresh_uses_stop_specific_reference(self):
        stop = {'Community': 'Thurcaston', 'Stop': 'Leicester Road',
                'Address': 'Leicester Road, Thurcaston, Leicestershire'}
        reference = {'source': 'osm_settlement', 'source_url': 'https://www.openstreetmap.org/node/1',
                     'geox': -1.16, 'geoy': 52.69}
        geocoder = Geocoder.__new__(Geocoder)
        geocoder.bboxes, geocoder.manual_pins = {}, {}
        geocoder.reference_stops = {'leicestershire::thurcaston::leicesterroad': reference}
        with (patch.object(leicestershire, 'read_timetables', return_value=[stop]),
              patch.object(leicestershire, 'Geocoder', return_value=geocoder),
              patch.object(geocoder, '_lookup_nominatim', return_value=None),
              patch.object(geocoder, 'save_caches'),
              patch.object(leicestershire, 'create_mobile_library_file') as write):
            leicestershire.run()
        row = write.call_args.args[1][0]
        self.assertEqual((row['GeoX'], row['GeoY'], row['Postcode']), (-1.16, 52.69, ''))

    def test_route_omissions_are_counted_separately_from_published_legs(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'omissions.csv'
            path.write_text(
                'reason\n'
                'At least one stop has no coordinates.\n'
                'Estimated travel from A to B takes 30 minutes.\n'
                'Stop times overlap.\n', encoding='utf-8')
            self.assertEqual(count_route_omissions(path), {
                'total': 3, 'missing_coordinates': 1, 'travel_time': 1, 'other': 1,
            })
            path.write_text('reason\n""\n', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'Empty route omission reason'):
                count_route_omissions(path)

    def test_automatic_upgrader_leaves_council_and_reviewed_locations_alone(self):
        row = {'Local authority': 'Test Council', 'Community': 'Example',
               'Stop': 'Village Hall', 'GeoX': '-2.12345', 'GeoY': '55.12345', 'Postcode': ''}
        council = {self.key: {'source': 'council_gis', 'source_url': 'https://council.example/map'}}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'test_council.csv'
            with path.open('w', encoding='utf-8', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=row)
                writer.writeheader()
                writer.writerow(row)
            with (patch.object(upgrade_coordinates, 'DATA_DIR', Path(temp)),
                  patch.object(upgrade_coordinates, 'search_nominatim') as search):
                for kwargs in ({'ref_stops': council},
                               {'gis_verified': {evidence_key(row)}},
                               {'manual_pins': {self.key: {'geox': -2.12345, 'geoy': 55.12345}}}):
                    self.assertEqual(upgrade_coordinates.upgrade_authority_stops('Test Council', **kwargs), (0, 0))
                search.assert_not_called()


if __name__ == '__main__':
    unittest.main()
