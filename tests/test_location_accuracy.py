import unittest
import csv
import tempfile
from pathlib import Path
from unittest.mock import patch

from scripts.combine import determine_accuracy, evidence_key
from scripts._common import cached_reviewed_location
from scripts.geocoder import Geocoder
from scripts import upgrade_coordinates


class LocationAccuracyTests(unittest.TestCase):
    def setUp(self):
        self.row = {
            'local_authority': 'Test Council', 'community': 'Example',
            'stop': 'Village Hall', 'geox': '-2.12345', 'geoy': '55.12345',
            'postcode': '',
        }
        self.key = 'testcouncil::example::villagehall'

    def test_manual_pin_only_applies_to_its_own_coordinates(self):
        pin = {'geox': -2.12345, 'geoy': 55.12345}
        self.assertEqual(determine_accuracy(self.row, {self.key: pin})[:2],
                         ('exact', 'manual_verified'))
        pin['geox'] = -2.2
        self.assertEqual(determine_accuracy(self.row, {self.key: pin})[:2],
                         ('community', 'unverified_coordinates'))

    def test_reviewed_override_is_credited_before_council_map(self):
        pin = {'geox': -2.12345, 'geoy': 55.12345}
        self.assertEqual(determine_accuracy(self.row, {self.key: pin},
                                            gis_verified={evidence_key(self.row)})[:2],
                         ('exact', 'manual_verified'))

    def test_geocoder_prefers_override_then_documented_council_data(self):
        geocoder = Geocoder.__new__(Geocoder)
        geocoder.bboxes = {}
        geocoder.manual_pins = {self.key: {'geox': -2.2, 'geoy': 55.2}}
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
        ref = {'geox': -2.12345, 'geoy': 55.12345, 'source': 'osm_search'}
        self.assertEqual(determine_accuracy(self.row, {}, {self.key: ref})[:2],
                         ('landmark', 'osm_poi'))
        ref['geoy'] = 55.2
        self.assertEqual(determine_accuracy(self.row, {}, {self.key: ref})[:2],
                         ('community', 'unverified_coordinates'))

    def test_matching_reference_remains_usable_if_an_old_pin_differs(self):
        pin = {'geox': -2.2, 'geoy': 55.2}
        ref = {'geox': -2.12345, 'geoy': 55.12345, 'source': 'osm_settlement'}
        self.assertEqual(determine_accuracy(self.row, {self.key: pin}, {self.key: ref})[:2],
                         ('community', 'osm_settlement'))

    def test_explicit_road_approximation_is_not_a_station_landmark(self):
        self.row['stop'] = 'Station Road'
        key = 'testcouncil::example::stationroad'
        ref = {'geox': -2.12345, 'geoy': 55.12345,
               'source': 'osm_search', 'accuracy': 'street'}
        self.assertEqual(determine_accuracy(self.row, {}, {key: ref})[:2],
                         ('street', 'osm_street_approx'))

    def test_scrapers_only_use_references_with_reviewable_map_sources(self):
        ref = {'geox': -2.12345, 'geoy': 55.12345, 'source': 'osm_search'}
        self.assertIsNone(cached_reviewed_location(
            {self.key: ref}, 'Test Council', 'Example', 'Village Hall'))
        ref['source_url'] = 'https://www.openstreetmap.org/way/1'
        self.assertEqual(cached_reviewed_location(
            {self.key: ref}, 'Test Council', 'Example', 'Village Hall'), ref)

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
