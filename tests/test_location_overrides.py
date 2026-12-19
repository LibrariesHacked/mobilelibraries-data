import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import manual_geocode
from scripts import _common
from scripts import combine
from scripts import routing
from scripts.location_overrides import load_overrides, override_row, require_applied


class ReviewedOverridesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.pins = self.root / 'manual_pins.json'
        self.pins.write_text('{}', encoding='utf-8')
        self.csv = self.root / 'test_council.csv'
        self.fields = ['local_authority', 'community', 'stop', 'geox', 'geoy']
        self.row = {'local_authority': 'Test Council', 'community': 'Example',
                    'stop': 'Village Hall', 'geox': '-2.00000', 'geoy': '55.00000'}
        with self.csv.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=self.fields)
            writer.writeheader()
            writer.writerow(self.row)
        self.patchers = [
            patch.object(manual_geocode, 'DATA_DIR', self.root),
            patch.object(manual_geocode, 'MANUAL_PINS_FILE', self.pins),
            patch.object(manual_geocode, 'BBOX_FILE', self.root / 'missing.json'),
        ]
        for patcher in self.patchers:
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_explicit_review_creates_only_stop_specific_override(self):
        manual_geocode.apply_manual_pin('Test Council', 'Example', 'Village Hall',
                                       55.1, -2.1, notes='Checked council map',
                                       reviewed_by='Reviewer', source_reference='https://example.org/map',
                                       accuracy='street', estimated_radius_m=300)
        entries = load_overrides(self.pins)
        self.assertEqual(list(entries), ['testcouncil::example::villagehall'])
        self.assertEqual((entries['testcouncil::example::villagehall']['accuracy'],
                          entries['testcouncil::example::villagehall']['estimated_radius_m']), ('street', 300))
        row = override_row(dict(self.row), entries)
        self.assertEqual((row['geox'], row['geoy']), ('-2.10000', '55.10000'))
        other = dict(self.row, community='Other')
        self.assertEqual(override_row(other, entries)['geox'], '-2.00000')
        with self.assertRaisesRegex(ValueError, 'has not been applied'):
            require_applied(self.row, entries)
        require_applied(row, entries)
        with self.csv.open(encoding='utf-8', newline='') as stream:
            self.assertEqual(next(csv.DictReader(stream))['geox'], '-2.10000')

    def test_missing_verification_or_stop_does_not_save_an_override(self):
        with self.assertRaisesRegex(ValueError, 'reviewer'):
            manual_geocode.apply_manual_pin('Test Council', 'Example', 'Village Hall',
                                           55.1, -2.1, notes='Checked')
        with self.assertRaisesRegex(ValueError, 'source reference'):
            manual_geocode.apply_manual_pin('Test Council', 'Example', 'Village Hall',
                                           55.1, -2.1, notes='Checked', reviewed_by='Reviewer')
        with self.assertRaisesRegex(ValueError, 'accuracy tier'):
            manual_geocode.apply_manual_pin('Test Council', 'Example', 'Village Hall',
                                           55.1, -2.1, notes='Checked', reviewed_by='Reviewer',
                                           source_reference='https://example.org/map')
        with self.assertRaisesRegex(ValueError, 'positive estimated radius'):
            manual_geocode.apply_manual_pin('Test Council', 'Example', 'Village Hall',
                                           55.1, -2.1, notes='Checked', reviewed_by='Reviewer',
                                           source_reference='https://example.org/map',
                                           accuracy='community', estimated_radius_m=0)
        with self.assertRaisesRegex(ValueError, 'No stop found'):
            manual_geocode.apply_manual_pin('Test Council', 'Example', 'Missing',
                                           55.1, -2.1, notes='Checked', reviewed_by='Reviewer',
                                           source_reference='https://example.org/map', accuracy='exact',
                                           estimated_radius_m=10)
        self.assertEqual(json.loads(self.pins.read_text()), {})
        with self.csv.open(encoding='utf-8', newline='') as stream:
            self.assertEqual(next(csv.DictReader(stream))['geox'], '-2.00000')

    def test_old_or_unverified_pin_is_not_accepted(self):
        self.pins.write_text(json.dumps({'testcouncil::example::villagehall': {
            'geox': -2, 'geoy': 55, 'source': 'manual_verified'}}), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'not been explicitly verified'):
            load_overrides(self.pins)

    def test_import_preflights_every_review_before_writing(self):
        queue = self.root / 'queue.csv'
        fields = ['local_authority', 'community', 'stop', 'new_latitude', 'new_longitude',
                  'verified', 'reviewed_by', 'source_reference', 'verification_notes',
                  'new_accuracy_tier', 'new_estimated_radius_m']
        good = {'local_authority': 'Test Council', 'community': 'Example', 'stop': 'Village Hall',
                'new_latitude': '55.1', 'new_longitude': '-2.1', 'verified': 'yes',
                'reviewed_by': 'Reviewer', 'source_reference': 'https://example.org/map',
                'verification_notes': 'Checked map', 'new_accuracy_tier': 'street',
                'new_estimated_radius_m': '300'}
        with queue.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerows([good, dict(good, stop='Missing')])
        with self.assertRaisesRegex(ValueError, 'No stop found'):
            manual_geocode.import_review_queue(queue)
        self.assertEqual(json.loads(self.pins.read_text()), {})
        with self.csv.open(encoding='utf-8', newline='') as stream:
            self.assertEqual(next(csv.DictReader(stream))['geox'], '-2.00000')
        good['verified'] = ''
        with queue.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerow(good)
        with self.assertRaisesRegex(ValueError, 'verified=yes'):
            manual_geocode.import_review_queue(queue)

    def test_saving_failure_does_not_change_authority_data(self):
        with patch.object(manual_geocode, 'save_manual_pins', side_effect=OSError('disk error')):
            with self.assertRaisesRegex(OSError, 'disk error'):
                manual_geocode.apply_manual_pin('Test Council', 'Example', 'Village Hall',
                                               55.1, -2.1, notes='Checked', reviewed_by='Reviewer',
                                               source_reference='https://example.org/map',
                                               accuracy='exact', estimated_radius_m=10)
        with self.csv.open(encoding='utf-8', newline='') as stream:
            self.assertEqual(next(csv.DictReader(stream))['geox'], '-2.00000')

    def test_shared_writer_applies_override_to_dict_and_sequence(self):
        manual_geocode.apply_manual_pin('Test Council', 'Example', 'Village Hall', 55.1, -2.1,
                                       notes='Checked', reviewed_by='Reviewer', source_reference='https://example.org/map',
                                       accuracy='exact', estimated_radius_m=10)
        entries = load_overrides(self.pins)
        row = dict(self.row, route='Route', mobile_name='Mobile', arrival='09:00')
        sequence = [row.get(column, '') for column in _common.SCHEMA_COLUMNS]
        with patch.object(_common, 'DATA_OUTPUT', self.root), patch.object(_common, 'load_overrides', return_value=entries):
            _common.create_mobile_library_file('output.csv', [row, sequence])
        with (self.root / 'output.csv').open(encoding='utf-8', newline='') as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual([(r['geox'], r['geoy']) for r in rows], [('-2.10000', '55.10000')] * 2)

    def test_routing_refuses_a_stale_override(self):
        manual_geocode.apply_manual_pin('Test Council', 'Example', 'Village Hall', 55.1, -2.1,
                                       notes='Checked', reviewed_by='Reviewer', source_reference='https://example.org/map',
                                       accuracy='exact', estimated_radius_m=10)
        entries = load_overrides(self.pins)
        with self.csv.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=self.fields)
            writer.writeheader()
            writer.writerow(self.row)
        with (patch.object(routing, 'DATA_DIR', self.root),
              patch.object(routing, 'ROUTES_DIR', self.root / 'routes'),
              patch.object(routing, 'load_overrides', return_value=entries)):
            with self.assertRaisesRegex(ValueError, 'has not been applied'):
                routing.generate_routes_for_authority('test_council', engine='osrm')
        manual_geocode.write_authority_updates(manual_geocode.prepare_authority_updates(entries))
        with self.csv.open(encoding='utf-8', newline='') as stream:
            require_applied(next(csv.DictReader(stream)), entries)

    def test_override_postcode_is_applied_and_checked(self):
        manual_geocode.apply_manual_pin('Test Council', 'Example', 'Village Hall', 55.1, -2.1,
                                       notes='Checked', reviewed_by='Reviewer', source_reference='https://example.org/map',
                                       accuracy='exact', estimated_radius_m=10)
        entries = load_overrides(self.pins)
        entries['testcouncil::example::villagehall']['postcode'] = 'AB1 2CD'
        row = dict(self.row, postcode='AB1 2EF')
        applied = override_row(row, entries)
        self.assertEqual(applied['postcode'], 'AB1 2CD')
        require_applied(applied, entries)
        applied['postcode'] = 'AB1 2EF'
        with self.assertRaisesRegex(ValueError, 'has not been applied'):
            require_applied(applied, entries)

    def test_national_build_rejects_an_override_for_a_removed_stop(self):
        manual_geocode.apply_manual_pin('Test Council', 'Example', 'Village Hall', 55.1, -2.1,
                                       notes='Checked', reviewed_by='Reviewer', source_reference='https://example.org/map',
                                       accuracy='exact', estimated_radius_m=10)
        with self.csv.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=self.fields)
            writer.writeheader()
            writer.writerow(dict(self.row, stop='Different stop'))
        with (patch.object(combine, 'DATA_DIR', self.root),
              patch.object(combine, 'MANUAL_PINS_FILE', self.pins),
              patch.object(combine, 'sync_library_services_reference')):
            with self.assertRaisesRegex(ValueError, 'no matching stop'):
                combine.combine_datasets()

    def test_review_queue_includes_omitted_travel_issues_and_prioritises_radius(self):
        def write_csv(name, fields, rows):
            with (self.root / name).open('w', encoding='utf-8', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=fields)
                writer.writeheader()
                writer.writerows(rows)

        rows = [dict(self.row, mobile_name='Van', route='Route', stop=stop)
                for stop in ('Small', 'Large')]
        write_csv('uk_mobile_library_stops.csv', list(rows[0]), rows)
        accuracy = [dict(local_authority='Test Council', mobile_name='Van', route='Route',
                         stop=name, accuracy_tier='community', geocoding_source='settlement',
                         estimated_radius_m=radius)
                    for name, radius in (('Small', 1000), ('Large', 10000))]
        write_csv('uk_mobile_library_stops_accuracy.csv', list(accuracy[0]), accuracy)
        write_csv('services.csv', ['dataset_slug', 'local_authority', 'status'], [
            {'dataset_slug': 'test_council', 'local_authority': 'Test Council', 'status': 'Active Verified'},
            {'dataset_slug': 'test_council', 'local_authority': 'Old Council', 'status': 'Dissolved Historic Council'},
        ])
        reason = 'Estimated travel from Small to Large takes 60 minutes; timetable allows 5 minutes.'
        write_csv('uk_mobile_library_route_omissions.csv', ['dataset_slug', 'mobile', 'route', 'reason'], [
            {'dataset_slug': 'test_council', 'mobile': 'Van', 'route': 'Route', 'reason': reason},
        ])
        output = self.root / 'queue.csv'
        with patch.object(manual_geocode, 'ROOT', self.root):
            manual_geocode.export_review_queue(output)
        with output.open(encoding='utf-8', newline='') as stream:
            result = list(csv.DictReader(stream))
        self.assertEqual([r['stop'] for r in result], ['Large', 'Small'])
        self.assertTrue(all(r['review_priority'] == 'Critical' for r in result))
        self.assertTrue(all(f'Route omitted: {reason}' in r['notes'] for r in result))


if __name__ == '__main__':
    unittest.main()
