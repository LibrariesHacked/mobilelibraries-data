import unittest
import csv
import json
import os
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

from scripts.combine import count_route_omissions, determine_accuracy, evidence_key
from scripts._common import cached_reviewed_location
from scripts.geocoder import Geocoder
from scripts import leicestershire, midlothian, perth_and_kinross, upgrade_coordinates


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

    def test_documented_named_landmark_does_not_require_a_keyword(self):
        self.row['stop'] = 'The Golden Cup'
        key = 'testcouncil::example::thegoldencup'
        ref = {'geox': -2.12345, 'geoy': 55.12345, 'source': 'osm_search',
               'accuracy': 'landmark', 'source_url': 'https://www.openstreetmap.org/node/1'}
        self.assertEqual(determine_accuracy(self.row, {}, {key: ref})[:2], ('landmark', 'osm_poi'))
        del ref['source_url']
        self.assertEqual(determine_accuracy(self.row, {}, {key: ref})[:2], ('street', 'osm_street_approx'))

    def test_area_reference_preserves_its_broad_accuracy(self):
        ref = {'geox': -2.12345, 'geoy': 55.12345, 'source': 'osm_area',
               'accuracy': 'area', 'source_url': 'https://www.openstreetmap.org/relation/1',
               'estimated_radius_m': 8800}
        self.assertEqual(determine_accuracy(self.row, {}, {self.key: ref}),
                         ('community', 'osm_area', 8800, False))
        geocoder = Geocoder.__new__(Geocoder)
        geocoder.bboxes, geocoder.manual_pins, geocoder.reference_stops = {}, {}, {self.key: ref}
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
                report = MagicMock(valid=True)
                report.flatten.return_value = []
                with (patch.object(midlothian, 'MIDLOTHIAN_SCHEDULE', schedule),
                      patch.object(midlothian, 'get_html', return_value=''),
                      patch.object(midlothian, 'load_overrides', return_value={}),
                      patch.object(midlothian, 'geocode_location', side_effect=AssertionError('unexpected lookup')),
                      patch.object(midlothian, 'Schema'),
                      patch.object(midlothian, 'Resource') as resource):
                    resource.return_value.validate.return_value = report
                    midlothian.main()
                with Path('data/midlothian.csv').open(newline='') as stream:
                    rows = list(csv.DictReader(stream))
                self.assertEqual([(r['Stop'], r['GeoX'], r['GeoY']) for r in rows],
                                 [('St Clair Mews', '-3.1', '55.8'),
                                  ('Whitehill', '-3.03', '55.88')])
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
                with (patch.object(perth_and_kinross, 'get_html', return_value=html),
                      patch.object(perth_and_kinross, 'Geocoder') as geocoder,
                      patch.object(perth_and_kinross, 'create_mobile_library_file') as write,
                      patch.object(perth_and_kinross, 'reverse_geocode_postcode',
                                   side_effect=AssertionError('unexpected postcode lookup')),
                      patch.object(perth_and_kinross, 'Schema'),
                      patch.object(perth_and_kinross, 'Resource') as resource):
                    geocoder.return_value.manual_pins = {}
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
        page = MagicMock()
        page.extract_text.return_value = 'Route 8 - Monday\n1 Jan'
        page.extract_tables.return_value = [[
            ['Village', 'Stop', 'Arrival', 'Departure'],
            ['Thurcaston', 'Leicester Road', '09:00', '09:30'],
        ]]
        pdf = MagicMock()
        pdf.__enter__.return_value.pages = [page]
        reference = {'source': 'osm_settlement', 'source_url': 'https://www.openstreetmap.org/node/1',
                     'geox': -1.16, 'geoy': 52.69}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'timetable.pdf'
            path.touch()
            cache = Path(temp) / 'cache.json'
            cache.write_text('{"Thurcaston": {"longitude": -1.1, "latitude": 52.6, "postcode": "LE1 1AA"}}')
            with (patch.object(leicestershire, 'FILES', [('Van', path, 'https://example.org')]),
                  patch.object(leicestershire, 'GEOCODE_CACHE', cache),
                  patch.object(leicestershire, 'load_geocache', return_value={
                      'leicestershire::thurcaston::leicesterroad': reference}),
                  patch.object(leicestershire.pdfplumber, 'open', return_value=pdf),
                  patch.object(leicestershire, 'first_visit_date', return_value='2026-01-05'),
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
