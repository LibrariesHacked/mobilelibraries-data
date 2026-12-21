import json
import re
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import angus
import carmarthenshire
import cheshire_west_and_chester
import derbyshire
import east_riding_of_yorkshire as east_riding
import eilean_siar
import fife
import flintshire
import highland
import lancashire
import leicestershire
import norfolk
import north_somerset
import north_lincolnshire
import nottinghamshire
import staffordshire
import the_scottish_borders as borders
import validate


class PublishedTimetableTests(unittest.TestCase):
    def test_lancashire_uses_council_rota_and_distinguishes_active_stops(self):
        source = json.loads(Path('raw/lancashire/2026-12-19/arcgis_features.json').read_text())
        features = [f for f in source['features'] if f['attributes']['OBJECTID'] in (78, 79, 192, 395, 504)]
        geocoder = MagicMock()
        geocoder._lookup_osm_places.return_value = []
        geocoder.resolve.return_value = {'geox': -2.7, 'geoy': 54.0}
        issues = []
        rows = lancashire.parse_features(features, geocoder, date(2026, 12, 19), issues)
        self.assertEqual(len(rows), 3)
        warton = [row for row in rows if row['Community'] == 'Warton']
        self.assertEqual(len({row['Stop'] for row in warton}), 2)
        self.assertEqual({row['Start'] for row in warton}, {'2026-12-21'})
        forton = next(row for row in rows if row['Community'] == 'Forton')
        self.assertEqual((forton['Arrival'], forton['Departure']), ('14:00', '14:30'))
        self.assertTrue(any('suspended' in issue for issue in issues))
        self.assertTrue(any('home-library' in issue for issue in issues))

    def test_lancashire_rejects_changed_council_rota_rule(self):
        layer = {'title': 'Mobile Library Timetables',
                 'layerDefinition': {'definitionExpression': "HomeLibraryService = ''"},
                 'popupInfo': {'expressionInfos': [{'name': 'expr0',
                    'expression': 'var freq = 28; $feature.KnownVisit; $feature.Suspended==0'}]}}
        with self.assertRaisesRegex(ValueError, 'recurrence or inclusion rules changed'):
            lancashire.check_web_map({'operationalLayers': [layer]})

    def test_cheshire_west_reads_cross_year_cycles_and_closures(self):
        source = Path('raw/cheshire_west_and_chester/2026-12-19/mobile_library_service.html')
        records = cheshire_west_and_chester.parse_page(source.read_text(encoding='utf-8'))
        self.assertEqual(len(records), 72)
        monday = next(r for r in records if r['week'] == 'Week one' and r['day'] == 'Monday')
        self.assertEqual((monday['start'], monday['end'], monday['exceptions']),
                         ('2026-12-14', '2027-06-21', '2027-03-29,2027-05-31'))
        thursday = next(r for r in records if r['week'] == 'Week two' and r['day'] == 'Thursday')
        self.assertEqual(thursday['start'], '2027-01-14')
        self.assertFalse(any(r['week'] == 'Week three' and r['day'] == 'Monday' for r in records))

    def test_cheshire_west_rejects_unanchored_or_irregular_dates(self):
        with self.assertRaisesRegex(ValueError, 'explicit source year'):
            cheshire_west_and_chester.parse_weeks_beginning('weeks beginning 4 January, 25 January')
        with self.assertRaisesRegex(ValueError, 'three-week'):
            cheshire_west_and_chester.parse_weeks_beginning('weeks beginning 4 January 2027, 1 February')

    def test_highland_does_not_replace_data_when_a_route_is_unreadable(self):
        pages = [('Mobile', 'https://example.org/timetable', Path('source.html'))]
        with (patch.object(highland, 'download_raw_pages', return_value=pages),
              patch.object(highland, 'parse_page', return_value=[]),
              patch.object(highland.c, 'write_mobile_library_file') as write):
            with self.assertRaisesRegex(ValueError, 'no readable stops'):
                highland.run()
            write.assert_not_called()

    def test_highland_preserves_source_html_encoding(self):
        response = MagicMock(content='<p>09:00 – 09:30</p>'.encode())
        with tempfile.TemporaryDirectory() as temp:
            with (patch.object(highland, 'RAW_DIR', Path(temp)),
                  patch.object(highland, 'TIMETABLE_PAGES', [('Mobile', 'https://example.org/timetable')]),
                  patch.object(highland.requests, 'get', return_value=response),
                  patch.object(highland.time, 'sleep')):
                pages = highland.download_raw_pages()
            self.assertEqual(pages[0][2].read_bytes(), response.content)

    def test_highland_recovers_encoded_dashes_and_stop_names(self):
        source = Path('raw/highland/2026-12-19/brora-mobile-library-timetable.html')
        stops = highland.parse_page('Brora Mobile', 'https://example.org/brora', source)
        self.assertEqual(len(stops), 100)
        community_centre = next(s for s in stops if s['stop'] == 'Embo Community Centre Stop')
        self.assertEqual((community_centre['arrival'], community_centre['departure']),
                         ('12:30', '13:00'))
        fort_william = highland.parse_page(
            'Fort William Mobile', 'https://example.org/fort-william',
            Path('raw/highland/2026-12-19/fort-william-mobile-library-timetable.html'))
        acharacle = next(s for s in fort_william if s['stop'] == 'Acharacle Day Centre')
        self.assertEqual((acharacle['arrival'], acharacle['departure']), ('13:40', '14:00'))

    def test_highland_flags_inferred_dates_and_assumed_hours(self):
        issues = []
        stops = highland.parse_page('Skye', 'https://example.org/skye',
                                   Path('raw/highland/2026-12-19/skye-and-lochalsh-mobile-library-timetable.html'),
                                   issues)
        broadford = next(s for s in stops if s['stop'] == 'Heaste')
        self.assertEqual((broadford['start'], broadford['end']), ('2026-10-22', '2026-12-24'))
        self.assertTrue(any('dates inferred' in issue for issue in issues))
        carr_brae = next(s for s in stops if s['stop'] == 'Carr Brae')
        self.assertEqual((carr_brae['arrival'], carr_brae['departure']), ('09:00', '17:00'))
        self.assertTrue(any('Carr Brae' in issue and '10:15' in issue for issue in issues))

    def test_highland_recovers_untimed_invergordon_stops_and_schools(self):
        issues = []
        stops = highland.parse_untimed_invergordon(
            'https://example.org/invergordon',
            Path('raw/highland/2026-12-19/invergordon-mobile-library-timetable.html'), issues)
        self.assertEqual(len({(s['route'], s['stop']) for s in stops}), 35)
        self.assertTrue(any(s['stop'] == 'Tore Primary School' and s['private'] for s in stops))
        self.assertFalse(any('Calling at:' in s['stop'] for s in stops))
        self.assertFalse(any(s['start'] in ('2026-04-12', '2026-05-09') for s in stops))
        self.assertTrue(any('excluded non-Tuesday' in issue for issue in issues))

    def test_highland_finds_documented_community_in_named_stop(self):
        geocoder = MagicMock()
        geocoder._lookup_place.side_effect = lambda name, authority, **kwargs: (
            {'source': 'place_api'} if name == 'Dunnet' else None)
        matches = {}
        self.assertEqual(highland.lookup_community(geocoder, 'Dunnet Village Hall',
                                                  'Dunnet Village Hall', matches), 'Dunnet')
        self.assertEqual(highland.lookup_community(geocoder, 'Dunnet Village Hall',
                                                  'Dunnet Village Hall', matches), 'Dunnet')
        self.assertEqual(geocoder._lookup_place.call_count, 1)
        self.assertEqual(highland.lookup_community(geocoder, 'Benmore Cottage',
                                                  'Benmore Cottage', matches), 'Benmore Cottage')
        self.assertEqual(geocoder._lookup_place.call_count, 2)
        self.assertEqual(highland.lookup_community(geocoder, 'Unknown Hall',
                                                  'Unknown Hall', matches), 'Unknown Hall')
        self.assertEqual(highland.lookup_community(geocoder, 'Dunnet',
                                                  'Village Hall', matches), 'Dunnet')
        self.assertEqual(highland.community_candidate('Embo Community Centre Stop',
                                                      'Embo Community Centre Stop'), 'Embo')

    def test_highland_requires_review_of_automatic_route_outliers(self):
        common = {'Mobile name': 'Van', 'Route': 'Route', 'Type': 'Public'}
        stops = [
            {**common, 'Stop': 'First', 'GeoX': -4.0, 'GeoY': 58.0,
             'Arrival': '10:00', 'Departure': '10:10'},
            {**common, 'Stop': 'Outlier', 'GeoX': -5.0, 'GeoY': 56.0,
             'Arrival': '10:20', 'Departure': '10:30'},
            {**common, 'Stop': 'Second', 'GeoX': -4.1, 'GeoY': 58.0,
             'Arrival': '10:40', 'Departure': '10:50'},
        ]
        with self.assertRaisesRegex(ValueError, 'Outlier'):
            highland.require_route_location_review(stops, ['place_api'] * 3)
        highland.require_route_location_review(stops, ['place_api', 'manual_override', 'place_api'])
        highland.require_route_location_review(stops[:2], ['place_api'] * 2)

    def test_highland_disambiguates_places_using_route_anchors(self):
        places = [
            {'geox': -5.6, 'geoy': 57.2, 'source': 'osm_settlement', 'source_url': 'https://osm.org/node/1'},
            {'geox': -4.14, 'geoy': 58.01, 'source': 'osm_settlement', 'source_url': 'https://osm.org/node/2'},
        ]
        self.assertEqual(highland.select_route_place(places, {(-4.13, 58.01), (-4.11, 58.03)}), places[1])
        self.assertIsNone(highland.select_route_place(places, {(-4.13, 58.01)}))
        self.assertIsNone(highland.select_route_place(places, {(-4.13, 58.01), (-5.61, 57.2)}))

    def test_highland_requires_context_for_generic_place_names(self):
        geocoder = MagicMock()
        geocoder._lookup_osm_places.return_value = [
            {'geox': -5.0, 'geoy': 56.8, 'source': 'osm_settlement', 'source_url': 'https://osm.org/node/1'}
        ]
        stop = {'Mobile name': 'Van', 'Route': 'Route', 'Community': 'Quarry', 'Stop': 'Quarry',
                'Type': 'Public', 'GeoX': -5.0, 'GeoY': 56.8, 'Postcode': ''}
        highland.resolve_route_places(geocoder, [stop], ['osm_settlement'], [])
        self.assertEqual((stop['GeoX'], stop['GeoY']), ('', ''))
        geocoder.remember_stop.assert_not_called()

    def test_highland_does_not_conflate_same_named_stops_on_different_routes(self):
        geocoder = MagicMock()
        places = [
            {'geox': -4.4, 'geoy': 58.5, 'source': 'osm_settlement', 'source_url': 'https://osm.org/node/1'},
            {'geox': -5.7, 'geoy': 57.8, 'source': 'osm_settlement', 'source_url': 'https://osm.org/node/2'},
        ]
        geocoder._lookup_osm_places.return_value = places
        stops = [
            {'Mobile name': 'Van', 'Route': route, 'Community': 'Midtown', 'Stop': 'Midtown',
             'Type': 'Public', 'GeoX': '', 'GeoY': '', 'Postcode': ''}
            for route in ('North', 'West')
        ]
        stops.extend([
            {'Mobile name': 'Van', 'Route': route, 'Community': str(i), 'Stop': str(i),
             'Type': 'Public', 'GeoX': lon, 'GeoY': lat, 'Postcode': ''}
            for route, lon, lat in [('North', -4.41, 58.5), ('North', -4.42, 58.5),
                                     ('West', -5.71, 57.8), ('West', -5.72, 57.8)]
            for i in [f'{route}{lon}']
        ])
        sources = ['none', 'none'] + ['manual_override'] * 4
        issues = []
        highland.resolve_route_places(geocoder, stops, sources, issues)
        self.assertEqual([stop['GeoX'] for stop in stops[:2]], ['', ''])
        self.assertEqual(len(issues), 2)
        geocoder.remember_stop.assert_not_called()

    def test_highland_does_not_overwrite_existing_route_estimate_for_same_name(self):
        geocoder = MagicMock()
        geocoder._lookup_osm_places.return_value = [
            {'geox': -5.1, 'geoy': 56.8, 'source': 'osm_settlement',
             'source_url': 'https://osm.org/node/1'}
        ]
        existing = {'Mobile name': 'Van', 'Route': 'North', 'Community': 'Clashmore',
                    'Stop': 'Clashmore', 'Type': 'Public', 'GeoX': -4.2, 'GeoY': 57.8, 'Postcode': ''}
        other = {**existing, 'Route': 'South', 'GeoX': '', 'GeoY': ''}
        stops = [existing, other]
        highland.resolve_route_places(geocoder, stops, ['community_reference', 'none'], [])
        self.assertEqual((existing['GeoX'], other['GeoX']), (-4.2, ''))
        geocoder.remember_stop.assert_not_called()

    def test_highland_estimates_only_nearby_timed_stops_from_a_sourced_anchor(self):
        geocoder = highland.Geocoder.__new__(highland.Geocoder)
        geocoder.bboxes, geocoder.manual_pins = {}, {}
        geocoder._council_points = {}
        geocoder.reference_stops = {
            'highland::village::hall': {
                'geox': -4.1, 'geoy': 58.1, 'source': 'osm_search', 'accuracy': 'street',
                'source_url': 'https://www.openstreetmap.org/way/1',
            }
        }
        common = {'Local authority': 'Highland', 'Mobile name': 'Van', 'Route': 'Route', 'Day': 'Monday',
                  'Frequency': 'FREQ=WEEKLY;INTERVAL=3', 'Start': '2026-01-05', 'End': '',
                  'Exceptions': '', 'Type': 'Public', 'Timetable': 'https://example.org/timetable'}
        stops = [
            {**common, 'Community': 'Village', 'Stop': 'Hall', 'GeoX': -4.1, 'GeoY': 58.1,
             'Arrival': '10:00', 'Departure': '10:30'},
            {**common, 'Community': 'Unknown', 'Stop': 'Road', 'GeoX': '', 'GeoY': '',
             'Arrival': '10:35', 'Departure': '10:45'},
            {**common, 'Community': 'Far', 'Stop': 'Far', 'GeoX': '', 'GeoY': '',
             'Arrival': '11:00', 'Departure': '11:10'},
            {**common, 'Community': 'Private', 'Stop': 'Private', 'GeoX': '', 'GeoY': '',
             'Arrival': '10:35', 'Departure': '10:45', 'Type': 'Private'},
        ]
        sources = ['osm_search', 'none', 'none', 'none']
        highland.resolve_nearby_route_stops(geocoder, stops, sources, [])
        self.assertEqual((stops[1]['GeoX'], stops[1]['GeoY']), (-4.1, 58.1))
        entry = geocoder.reference_stops['highland::unknown::road']
        self.assertEqual((entry['source'], entry['source_url']),
                         ('community_reference', 'https://www.openstreetmap.org/way/1'))
        self.assertGreaterEqual(entry['estimated_radius_m'], 13633)
        self.assertIn('Village / Hall', entry['notes'])
        self.assertEqual((stops[2]['GeoX'], stops[3]['GeoX']), ('', ''))

    def test_highland_refresh_uses_sourced_locations_not_previous_coordinates(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            old = directory / 'highland.csv'
            old.write_text('mobile_name,community,stop,geox,geoy,postcode\n'
                           'Van,Town,Hall,-4,57,IV1 1AA\n'
                           'Van,Town,Shop,-4,57,IV1 1AA\n', encoding='utf-8')
            common = {'mobile': 'Van', 'route': 'Route', 'community': 'Town',
                      'address': 'Town', 'arrival': '10:00', 'departure': '10:30',
                      'day': 'Monday', 'start': '2026-01-05', 'end': '', 'exceptions': '',
                      'url': 'https://example.org/timetable'}
            stops = [{**common, 'stop': name} for name in ('Hall', 'Shop', 'House call')]
            stops.extend([
                {**common, 'stop': 'Village', 'dynamic': True},
                {**common, 'stop': 'School', 'dynamic': True, 'private': True},
                {**common, 'stop': 'Earlish H/B M/R'},
            ])
            geocoder = MagicMock()
            geocoder._lookup_osm_places.return_value = []
            geocoder.resolve.side_effect = [
                {'geox': -4.1, 'geoy': 57.1, 'source': 'osm_search',
                 'source_url': 'https://www.openstreetmap.org/node/1'},
                {'geox': '', 'geoy': '', 'postcode': '', 'source': 'none'},
                {'geox': -4.2, 'geoy': 57.2, 'source': 'place_api',
                 'source_url': 'https://example.org/places', 'accuracy': 'community'},
            ]
            written = []

            def write_candidate(path, rows):
                written.extend(rows)
                path.write_text('refreshed', encoding='utf-8')

            with (patch.object(highland, 'DATA_FILE', old),
                  patch.object(highland, 'RAW_DIR', directory),
                  patch.object(highland.c, 'DATA_OUTPUT', directory),
                  patch.object(highland, 'download_raw_pages', return_value=[
                      ('Van', 'https://example.org/timetable', directory / 'source.html')]),
                  patch.object(highland, 'parse_page', return_value=stops),
                  patch.object(highland, 'Geocoder', return_value=geocoder),
                  patch.object(highland.c, 'write_mobile_library_file', side_effect=write_candidate),
                  patch.object(highland.c, 'validate_dataset', return_value=True),
                  patch.object(highland, 'update_service')):
                highland.run()

            self.assertEqual(geocoder.resolve.call_count, 3)
            self.assertFalse(geocoder.resolve.call_args_list[0].kwargs['area_only'])
            self.assertTrue(geocoder.resolve.call_args_list[2].kwargs['area_only'])
            self.assertEqual((written[0]['GeoX'], written[0]['GeoY']), (-4.1, 57.1))
            self.assertEqual((written[1]['GeoX'], written[1]['GeoY'], written[1]['Postcode']),
                             ('', '', ''))
            self.assertEqual((written[2]['GeoX'], written[2]['GeoY'], written[2]['Type']),
                             ('', '', 'Private'))
            self.assertEqual((written[3]['GeoX'], written[3]['GeoY'], written[3]['Type']),
                             (-4.2, 57.2, 'Dynamic'))
            self.assertEqual((written[4]['GeoX'], written[4]['GeoY'], written[4]['Type']),
                             ('', '', 'Private'))
            self.assertEqual((written[5]['GeoX'], written[5]['GeoY'], written[5]['Type']),
                             ('', '', 'Private'))

    def test_eilean_siar_extracts_all_areas_and_split_days(self):
        counts = []
        for mobile, name, month, url in eilean_siar.SOURCES:
            visits = eilean_siar.parse_calendar(eilean_siar.RAW_DIR / name, 2026, month, mobile, url)
            counts.append(len(visits))
            self.assertTrue(all(v['Type'] == 'Dynamic' and v['Start'] == v['End'] for v in visits))
            if name == 'lewis_harris_jul_dec_2026.pdf':
                split = [v for v in visits if v['Start'] == '2026-09-22']
                self.assertEqual([(v['Community'], v['Arrival'], v['Departure']) for v in split],
                                 [('Ness', '09:00', '13:00'), ('Point', '13:00', '17:00')])
        self.assertEqual(counts, [78, 80, 73, 77])

    def test_eilean_siar_compression_preserves_only_listed_visits(self):
        mobile, name, month, url = eilean_siar.SOURCES[1]
        visits = eilean_siar.parse_calendar(eilean_siar.RAW_DIR / name, 2026, month, mobile, url)
        schedules = eilean_siar.compress_visits(visits)
        expanded = set()
        for row in schedules:
            current, end = date.fromisoformat(row['Start']), date.fromisoformat(row['End'])
            interval = int(row['Frequency'].split('=')[-1])
            exceptions = set(row['Exceptions'].split(','))
            while current <= end:
                if current.isoformat() not in exceptions:
                    expanded.add((row['Community'], current.isoformat(), row['Arrival'], row['Departure']))
                current += timedelta(weeks=interval)
        self.assertEqual(expanded, {(r['Community'], r['Start'], r['Arrival'], r['Departure']) for r in visits})

    def test_carmarthenshire_does_not_replace_data_when_index_has_no_stops(self):
        with (patch.object(carmarthenshire.c, 'save_raw', return_value='<html></html>'),
              patch.object(carmarthenshire.c, 'create_mobile_library_file') as write):
            with self.assertRaisesRegex(ValueError, 'index contains no stop pages'):
                carmarthenshire.main()
            write.assert_not_called()

    def test_carmarthenshire_uses_only_listed_visit_dates(self):
        html = '''<div id="content"><h1>Example</h1><div class="mobileLibraryDates">
            <p>Next visit: 22/12/2026 ~ Tuesday 14:45 - 16:00</p>
            <p>Location: Example - Hall</p><p>12/01/2027 ~ Tuesday 14:45 - 16:00</p>
            <p>23/02/2027 ~ Tuesday 14:45 - 16:00</p></div></div>'''
        stop = carmarthenshire.parse_stop_page(html, 'https://example.org/stop')
        schedule = stop['schedules'][0]
        self.assertEqual((schedule['start'], schedule['end'], schedule['interval'], schedule['exceptions']),
                         ('2026-12-22', '2027-02-23', 3, '2027-02-02'))

    def test_carmarthenshire_retains_multiple_day_and_time_patterns(self):
        html = '''<div id="content"><h1>Example</h1><div class="mobileLibraryDates">
            <p>31/12/2026 ~ Thursday 12:30 - 16:15</p>
            <p>04/01/2027 ~ Monday 09:30 - 12:30</p>
            <p>16/01/2027 ~ Saturday 09:30 - 13:00</p>
            <p>21/01/2027 ~ Thursday 12:30 - 16:15</p></div></div>'''
        schedules = carmarthenshire.parse_stop_page(html, 'https://example.org/stop')['schedules']
        self.assertEqual([(s['day'], s['arrival'], s['start'], s['end']) for s in schedules],
                         [('Thursday', '12:30', '2026-12-31', '2027-01-21'),
                          ('Monday', '09:30', '2027-01-04', '2027-01-04'),
                          ('Saturday', '09:30', '2027-01-16', '2027-01-16')])

    def test_carmarthenshire_flags_repeated_source_dates(self):
        html = '''<div id="content"><h1>Example</h1><div class="mobileLibraryDates">
            <p>12/01/2027 ~ Tuesday 09:45 - 11:45</p>
            <p>12/01/2027 ~ Tuesday 09:45 - 11:45</p></div></div>'''
        stop = carmarthenshire.parse_stop_page(html, 'https://example.org/stop')
        self.assertEqual(len(stop['schedules']), 1)
        self.assertEqual(stop['schedules'][0]['start'], stop['schedules'][0]['end'])
        self.assertTrue(any('repeats a visit' in issue for issue in stop['issues']))

    def test_flintshire_reads_all_partial_routes_and_dated_anchors(self):
        source = Path('raw/flintshire/2026-12-19/flintshire_connects.html').read_text(encoding='utf-8')
        stops = flintshire.parse_page(source)
        self.assertEqual(len(stops), 18)
        self.assertEqual({(s['route'], s['day'], s['start']) for s in stops}, {
            ('Week 1 — South West', 'Tuesday', '2027-01-19'),
            ('Week 2 — North West', 'Tuesday', '2027-01-05'),
            ('Week 2 — North Coast', 'Thursday', '2027-01-07'),
        })
        mostyn = next(s for s in stops if s['community'] == 'Mostyn')
        self.assertEqual((mostyn['arrival'], mostyn['departure']), ('12:30', '13:00'))

    def test_flintshire_rejects_missing_table_or_ambiguous_anchor(self):
        source = Path('raw/flintshire/2026-12-19/flintshire_connects.html').read_text(encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'missing a Connects route table'):
            flintshire.parse_page(source.replace('Week 2 &mdash; North Coast route (Thursday stops)',
                                                 'North Coast timetable'))
        with self.assertRaisesRegex(ValueError, 'unambiguous dated Treuddyn'):
            flintshire.parse_page(source.replace('Treuddyn</strong> &mdash; Tuesday 19 January 2027',
                                                 'Treuddyn</strong> &mdash; Tuesday 26 January 2027', 1))

    def test_partial_coverage_is_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            services = Path(temp) / 'services.csv'
            services.write_text('local_authority,has_mobile_service,notes\n'
                                'Flintshire,Yes,Partial coverage: school visits omitted\n',
                                encoding='utf-8')
            self.assertEqual(validate.partial_service_coverage(services),
                             ['Flintshire: Partial coverage: school visits omitted'])

    def test_north_lincolnshire_preserves_map_features_and_exact_popup_dates(self):
        root = Path('raw/north_lincolnshire/2026-12-19')
        features = north_lincolnshire.parse_features((root / 'mobile_libraryosm.js').read_text())
        calendar = north_lincolnshire.parse_calendar((root / 'index1.js').read_text())
        closure = north_lincolnshire.parse_closure((root / 'service.html').read_text())
        today = date(2026, 12, 19)
        schedules, issues = north_lincolnshire.make_schedules(features, calendar, closure, today)
        self.assertEqual(len(features), 110)
        self.assertEqual(len(schedules), 110)
        self.assertEqual(closure, (date(2026, 12, 21), date(2027, 1, 1)))
        self.assertTrue(any('Route 15' in issue and '2026-04-16' in issue for issue in issues))
        self.assertTrue(any('Route 34' in issue and '2026-02-04' in issue for issue in issues))
        self.assertTrue(any('Route 31' in issue and 'closure' in issue for issue in issues))
        for feature, schedule in zip(features, schedules):
            route = int(feature['properties']['route_no'])
            expected = {visit for visit in calendar[route]
                        if visit >= today and not closure[0] <= visit <= closure[1]}
            start = date.fromisoformat(schedule['Start'])
            end = date.fromisoformat(schedule['End'])
            interval = int(schedule['Frequency'].split('=')[-1])
            exceptions = set(schedule['Exceptions'].split(','))
            actual = {start + timedelta(days=n) for n in range(0, (end - start).days + 1, 7 * interval)
                      if (start + timedelta(days=n)).isoformat() not in exceptions}
            self.assertEqual(actual, expected)
            self.assertEqual(schedule['_point'], tuple(feature['geometry']['coordinates']))
        self.assertEqual(calendar[21][0], date(2026, 11, 23))
        self.assertEqual(calendar[31][0], date(2026, 11, 30))
        ambiguous = [row for row in schedules if row['Community'] == 'Roxby cum Risby'
                     and row['Stop'].startswith('South Street (')]
        self.assertEqual(len(ambiguous), 2)
        self.assertNotEqual(ambiguous[0]['_point'], ambiguous[1]['_point'])
        with self.assertRaisesRegex(ValueError, 'no current or future popup dates'):
            north_lincolnshire.make_schedules(features, calendar, closure, date(2029, 1, 1))

    def test_north_lincolnshire_flags_and_retains_future_wrong_weekday(self):
        feature = {'properties': {'route_no': 1, 'name': 'Example', 'addr': 'Hall',
                                  'day': 'Monday', 'time1': '10:00:00', 'time2': '10:30:00'},
                   'geometry': {'type': 'Point', 'coordinates': [-0.5, 53.5]}}
        calendar = {1: [date(2027, 1, 4), date(2027, 1, 12)]}
        schedules, issues = north_lincolnshire.make_schedules([feature], calendar, None, date(2027, 1, 1))
        self.assertEqual([(row['Day'], row['Start']) for row in schedules],
                         [('Monday', '2027-01-04'), ('Tuesday', '2027-01-12')])
        self.assertTrue(any('not a Monday' in issue for issue in issues))

    def test_north_lincolnshire_rejects_non_service_pages_without_overwriting_archive(self):
        root = Path('raw/north_lincolnshire/2026-12-19')
        responses = [MagicMock(content=(root / name).read_bytes())
                     for name in ['mobile_libraryosm.js', 'index1.js']]
        responses.append(MagicMock(content=b'<html><title>Security check</title></html>'))
        with tempfile.TemporaryDirectory() as temp:
            archive = Path(temp) / '2026-12-19'
            archive.mkdir()
            saved = archive / 'service.html'
            saved.write_bytes(b'previous source')
            with (patch.object(north_lincolnshire, 'RAW_DIR', Path(temp)),
                  patch.object(north_lincolnshire, 'date', wraps=date) as clock,
                  patch.object(north_lincolnshire.requests, 'get', side_effect=responses)):
                clock.today.return_value = date(2026, 12, 19)
                with self.assertRaisesRegex(ValueError, 'expected heading'):
                    north_lincolnshire.run()
            self.assertEqual(saved.read_bytes(), b'previous source')

    def test_north_lincolnshire_run_archives_and_resolves_council_points(self):
        root = Path('raw/north_lincolnshire/2026-12-19')
        files = ['mobile_libraryosm.js', 'index1.js', 'service.html']
        responses = [MagicMock(content=(root / name).read_bytes()) for name in files]
        with tempfile.TemporaryDirectory() as temp:
            with (patch.object(north_lincolnshire, 'RAW_DIR', Path(temp)),
                  patch.object(north_lincolnshire, 'date', wraps=date) as clock,
                  patch.object(north_lincolnshire.requests, 'get', side_effect=responses),
                  patch.object(north_lincolnshire, 'Geocoder') as geocoder,
                  patch.object(north_lincolnshire, 'create_mobile_library_file') as write,
                  self.assertLogs(level='WARNING')):
                clock.today.return_value = date(2026, 12, 19)
                geocoder.return_value.resolve.return_value = {'geox': -0.5, 'geoy': 53.5}
                north_lincolnshire.run()
            archived = Path(temp) / '2026-12-19'
            self.assertTrue(all((archived / name).read_bytes() == response.content
                                for name, response in zip(files, responses)))
            self.assertIn('conflicts with the published closure', (archived / 'source_issues.csv').read_text())
            self.assertEqual(len(write.call_args.args[1]), 110)
            self.assertEqual(geocoder.return_value.remember_stop.call_count, 110)
            self.assertEqual(geocoder.return_value.remember_stop.call_args.kwargs['source_url'],
                             north_lincolnshire.MAP_URL)

    def test_derbyshire_reports_conflicts_and_retains_stops(self):
        source_row = {'week': '1', 'place': 'Example (N)', 'location': 'Hall', 'day': 'Monday',
                      'arrival': '11:30', 'departure': '00:30', 'visits': [date(2027, 1, 4)]}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'source.pdf'
            with (patch.object(derbyshire, 'download_timetables', return_value=(2027, [path])),
                  patch.object(derbyshire, 'parse_timetable', return_value=([source_row], ['weekday conflict'])),
                  patch.object(derbyshire, 'Geocoder') as geocoder,
                  patch.object(derbyshire, 'create_mobile_library_file') as write,
                  self.assertLogs(level='WARNING')):
                geocoder.return_value.resolve.return_value = {}
                derbyshire.run()
            self.assertIn('weekday conflict', (Path(temp) / 'source_issues.csv').read_text())
            self.assertEqual(write.call_args.args[1][0]['Departure'], '00:30')

    def test_derbyshire_downloads_only_latest_published_year(self):
        page = MagicMock(url='https://council.example/timetable', content=b'''
            <a href="/old.pdf">Mobile library routes September to December 2026</a>
            <a href="/one.pdf">Mobile library routes January to March 2027</a>
            <a href="/two.pdf">Mobile library routes April to June 2027</a>''')
        one = MagicMock(content=b'first timetable')
        two = MagicMock(content=b'second timetable')
        with tempfile.TemporaryDirectory() as temp:
            with (patch.object(derbyshire, 'RAW_DIR', Path(temp)),
                  patch.object(derbyshire.requests, 'get', side_effect=[page, one, two]) as get):
                year, paths = derbyshire.download_timetables()
            self.assertEqual(year, 2027)
            self.assertEqual([path.read_bytes() for path in paths], [b'first timetable', b'second timetable'])
            self.assertEqual([call.args[0] for call in get.call_args_list],
                             [derbyshire.TIMETABLE_URL, 'https://council.example/one.pdf',
                              'https://council.example/two.pdf'])

    def test_derbyshire_council_pdfs_preserve_listed_dates_and_surface_conflicts(self):
        root = Path('raw/derbyshire/2026-12-19')
        january, jan_errors = derbyshire.parse_timetable(
            root / 'mobile-library-routes-january-to-march-2027-dates.pdf', 2027)
        april, apr_errors = derbyshire.parse_timetable(
            root / 'mobile-library-routes-april-to-june-2027-dates.pdf', 2027)
        self.assertTrue(any("Angler's Rest" in error and 'departure' in error for error in jan_errors))
        self.assertTrue(any('Willington' in error and 'not a Thursday' in error for error in jan_errors))
        self.assertTrue(any('Stanley' in error and 'not a Tuesday' in error for error in apr_errors))
        self.assertTrue(any('West Hallam' in error and 'not a Tuesday' in error for error in apr_errors))
        self.assertEqual(len(january), 181)
        self.assertEqual(len(april), 181)
        dove_holes = next(row for row in january if row['place'] == 'Dove Holes (N)')
        self.assertEqual(dove_holes['location'], 'Hallsteads, DCC Property Services building')
        expected = {}
        for row in january + april:
            mobile = 'South Mobile (Long Eaton)' if row['place'].endswith('(S)') else 'North Mobile (Buxton)'
            for visit in row['visits']:
                key = (mobile, f"Week {row['week']} - {row['day']}",
                       re.sub(r'\s*\([SN]\)$', '', row['place']), row['location'],
                       row['arrival'], row['departure'], visit.strftime('%A'))
                expected.setdefault(key, set()).add(visit)
        actual = {}
        for schedule in derbyshire.make_schedules(january + april):
            key = tuple(schedule[field] for field in
                        ('Mobile name', 'Route', 'Community', 'Stop', 'Arrival', 'Departure', 'Day'))
            start = date.fromisoformat(schedule['Start'])
            end = date.fromisoformat(schedule['End'])
            interval = int(schedule['Frequency'].split('=')[-1])
            exceptions = set(schedule['Exceptions'].split(','))
            actual.setdefault(key, set()).update(
                start + timedelta(days=n) for n in range(0, (end - start).days + 1, 7 * interval)
                if (start + timedelta(days=n)).isoformat() not in exceptions)
        self.assertEqual(actual, expected)
        barlborough = [row for row in january + april if row['place'] == 'Barlborough (N)']
        schedules = derbyshire.make_schedules(barlborough)
        visits = set()
        for schedule in schedules:
            start = date.fromisoformat(schedule['Start'])
            end = date.fromisoformat(schedule['End'])
            interval = int(schedule['Frequency'].split('=')[-1])
            exceptions = set(schedule['Exceptions'].split(','))
            visits.update(start + timedelta(days=n) for n in range(0, (end - start).days + 1, interval * 7)
                          if (start + timedelta(days=n)).isoformat() not in exceptions)
        self.assertEqual(visits, {visit for row in barlborough for visit in row['visits']})
        self.assertIn(date(2027, 3, 22), visits)
        self.assertNotIn(date(2027, 3, 29), visits)

    def test_nottinghamshire_fetches_current_route_even_if_older_archive_exists(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            old = root / '2026-01-01'
            old.mkdir()
            (old / 'route.pdf').write_bytes(b'old')
            current = root / '2026-12-19'
            response = MagicMock(content=b'current')
            with (patch.object(nottinghamshire, 'RAW_DIR', current),
                  patch.object(nottinghamshire.requests, 'get', return_value=response) as get,
                  patch.object(nottinghamshire.time, 'sleep')):
                files = nottinghamshire.download_raw_files([('Route', 'https://example.org/route.pdf')])
            self.assertEqual(files[0][2].read_bytes(), b'current')
            get.assert_called_once()

    def test_north_somerset_refuses_changed_schedule_source(self):
        page = MagicMock(content=f'<a href="{north_somerset.PDF_URL}">Mobile library timetable</a>'.encode(),
                         url=north_somerset.BASE_URL)
        pdf = MagicMock(content=b'changed')
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'mobile_library_timetable_aug26_mar27.pdf').write_bytes(b'approved')
            with (patch.object(north_somerset, 'RAW_DIR', root),
                  patch.object(north_somerset.requests, 'get', side_effect=[page, pdf])):
                with self.assertRaisesRegex(ValueError, 'timetable changed'):
                    north_somerset.download_raw_pdf()

    def test_east_riding_uses_selected_sourced_location(self):
        stop = {'Community': 'Example', 'Stop': 'Hall', 'Postcode': 'HU1 1AA',
                'GeoX': '', 'GeoY': '', 'Address': 'Hall, Example'}
        geocoder = MagicMock()
        geocoder.resolve.return_value = {'geox': -0.4, 'geoy': 53.7,
                                        'source': 'ref_cache:council_gis'}
        east_riding.resolve_stop_locations(geocoder, [stop])
        self.assertEqual((stop['GeoX'], stop['GeoY']), (-0.4, 53.7))
        geocoder.resolve.assert_called_once_with(east_riding.AUTHORITY_NAME, 'Example', 'Hall',
                                                  'HU1 1AA', 'Hall, Example')

    def test_angus_uses_source_week_and_excludes_cancelled_dates(self):
        stops = angus.parse_angus_pdf('raw/angus/2026-11-18/Mobile-Library-Timetable-Aut-2026-Spring-2027-.pdf')
        wellbank = next(s for s in stops if s['mobile'] == 'Van 1 - Isla'
                        and s['community'] == 'Wellbank' and s['stop'] == 'Gagiebank')
        self.assertEqual(('Van 1 - Isla - Week 2 - Monday', '2026-10-05', '2027-03-22', '2026-12-28'),
                         (wellbank['route'], wellbank['start'], wellbank['end'], wellbank['exceptions']))
        inverarity = next(s for s in stops if s['community'] == 'Inverarity' and s['day'] == 'Monday')
        self.assertEqual(('Week 1', '2027-01-04'), (inverarity['week'], inverarity['exceptions']))

    def test_angus_rejects_missing_or_inconsistent_dates(self):
        with self.assertRaisesRegex(ValueError, 'fortnightly'):
            angus.listed_schedule([['Monday dates Oct 5 | Nov 2', None]], 2026, 'Monday')
        with self.assertRaisesRegex(ValueError, 'Invalid or missing'):
            angus.listed_schedule([['Monday dates Oct 5', None]], 2026, 'Tuesday')

    def test_angus_retains_source_name_with_missing_closing_punctuation(self):
        with self.assertLogs(level='WARNING'):
            self.assertEqual(angus.extract_angus_location('Gowanbank (Dunnichen Avenue'),
                             ('Gowanbank (Dunnichen Avenue)', 'Gowanbank (Dunnichen Avenue)'))

    def test_angus_keeps_stops_with_decimal_times(self):
        stops = angus.parse_angus_pdf('raw/angus/2026-11-18/Mobile-Library-Timetable-Aut-2026-Spring-2027-.pdf')
        stop = next(s for s in stops if s['community'] == 'Monikie' and s['stop'] == 'Affleck Gardens')
        self.assertEqual((stop['arrival'], stop['departure']), ('15:10', '15:40'))
        self.assertTrue(any(s['community'] == 'Eassie' and s['stop'] == 'by school' for s in stops))

    def test_norfolk_rejects_incomplete_postcodes_without_dropping_stops(self):
        with self.assertLogs(level='WARNING'):
            self.assertEqual(norfolk.source_postcode('NR24 2', 'EDE 212', 'Garden Close'), '')
        self.assertEqual(norfolk.source_postcode('NR24 2AA', 'EDE 212', 'Garden Close'), 'NR24 2AA')

    def test_norfolk_discovers_route_pdfs_and_reads_listed_dates_and_stops(self):
        html = '<table><tr><th>CEN 114</th><td><a href="/route.pdf">PDF</a></td></tr></table>'
        self.assertEqual(norfolk.discover_route_pdfs(html),
                         {'CEN 114': 'https://www.norfolk.gov.uk/route.pdf'})
        with self.assertRaisesRegex(ValueError, 'unique PDF'):
            norfolk.discover_route_pdfs(html.replace('</td>', '<a href="/two.pdf">PDF</a></td>'))
        content = Path('raw/norfolk/2026-12-19/CEN114.pdf').read_bytes()
        result = norfolk.parse_route_pdf(content, 'CEN 114', 'https://example.org/route.pdf',
                                         date(2026, 12, 19))
        self.assertEqual(len(result['stops']), 5)
        self.assertEqual(result['visits'][0], date(2027, 1, 25))
        self.assertEqual(result['visits'][-1], date(2027, 11, 29))
        with self.assertRaisesRegex(ValueError, 'identity'):
            norfolk.parse_route_pdf(content, 'CEN 115', 'https://example.org/route.pdf',
                                    date(2026, 12, 19))

    def test_norfolk_reads_all_archived_route_pdfs(self):
        routes = norfolk.load_timetables(Path('raw/norfolk/2026-12-19'), date(2026, 12, 19))
        self.assertEqual(len(routes), 81)
        self.assertEqual(sum(len(route['stops']) for route in routes.values()), 939)
        stop = next(row for row in routes['CEN 322']['stops'] if 'INFANT SCHOOL' in row[1])
        self.assertEqual(stop[2:4], ['15:00', '15:40'])

    def test_norfolk_reports_source_differences(self):
        features = [{'attributes': {'OperatingCentre': 'CEN', 'RouteNumber': 101,
                                    'Village': 'Example', 'StopName': 'Map only'}}]
        routes = {'CEN 101': {'stops': [['Example', 'PDF only', '10:00', '10:30', '']]}}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'differences.csv'
            with self.assertLogs(level='WARNING'):
                norfolk.report_source_differences(features, routes, path)
            self.assertIn('map_only,CEN 101,Example,Map only', path.read_text())
            self.assertIn('timetable_only,CEN 101,Example,PDF only', path.read_text())

    def test_norfolk_fetches_all_features_even_when_a_page_is_short(self):
        feature = lambda object_id: {'attributes': {'OBJECTID': object_id}}
        responses = [json.dumps({'count': 3}),
                     json.dumps({'features': [feature(1)]}),
                     json.dumps({'features': [feature(2), feature(3)]})]
        with patch.object(norfolk, 'save_raw', side_effect=responses):
            self.assertEqual([f['attributes']['OBJECTID'] for f in norfolk.fetch_features(Path('raw'))],
                             [1, 2, 3])
        responses = [json.dumps({'count': 2}), json.dumps({'features': [feature(1)]}),
                     json.dumps({'features': [feature(1)]})]
        with patch.object(norfolk, 'save_raw', side_effect=responses):
            with self.assertRaisesRegex(ValueError, 'duplicate object ID'):
                norfolk.fetch_features(Path('raw'))

    def test_norfolk_output_contains_only_listed_route_visits(self):
        source = {'source_url': 'https://council.example/route.pdf',
                  'visits': [date(2027, 1, 4), date(2027, 2, 1), date(2027, 3, 22)],
                  'stops': [['EXAMPLE', 'HALL', '10:00', '10:30', '']]}
        feature = {'attributes': {'OBJECTID': 1, 'OperatingCentre': 'CEN', 'RouteNumber': 101,
                                  'Village': 'EXAMPLE', 'StopName': 'HALL',
                                  'Arrival': '10:00', 'Departure': '10:30'},
                   'geometry': {'x': 1.1, 'y': 52.6}}
        geocoder = MagicMock()
        geocoder.resolve.return_value = {'geox': 1.1, 'geoy': 52.6}
        stops = norfolk.build_stops([feature], {'CEN 101': source}, geocoder)
        self.assertEqual([(stop['Start'], stop['End'], stop['Timetable']) for stop in stops],
                         [('2027-01-04', '2027-03-22', source['source_url'])])
        row = stops[0]
        start, end = date.fromisoformat(row['Start']), date.fromisoformat(row['End'])
        excluded = set(row['Exceptions'].split(','))
        visits = {start + timedelta(days=n) for n in range(0, (end - start).days + 1, 7)
                  if (start + timedelta(days=n)).isoformat() not in excluded}
        self.assertEqual(visits, set(source['visits']))
        geocoder.remember_stop.assert_called_once()

    def test_norfolk_retains_timetable_stop_with_invalid_map_point(self):
        source = {'source_url': 'https://council.example/route.pdf',
                  'visits': [date(2027, 1, 4)], 'stops': [['EXAMPLE', 'HALL', '10:00', '10:30', '']]}
        feature = {'attributes': {'OperatingCentre': 'CEN', 'RouteNumber': 101,
                                  'Village': 'EXAMPLE', 'StopName': 'HALL'},
                   'geometry': {'x': 'NaN', 'y': 'NaN'}}
        geocoder = MagicMock()
        geocoder.resolve.return_value = {'geox': '', 'geoy': ''}
        with self.assertLogs(level='WARNING'):
            stops = norfolk.build_stops([feature], {'CEN 101': source}, geocoder)
        self.assertEqual(len(stops), 1)
        self.assertEqual(stops[0]['GeoX'], '')
        geocoder.remember_stop.assert_not_called()

    def test_leicestershire_requires_every_timetable_before_geocoding(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'missing.pdf'
            with (patch.object(leicestershire, 'FILES', [('Van', path, 'https://example.org')]),
                  patch.object(leicestershire, 'Geocoder') as geocoder):
                with self.assertRaisesRegex(FileNotFoundError, 'missing.pdf'):
                    leicestershire.run()
                geocoder.assert_not_called()

    def test_leicestershire_keeps_continuation_rows_from_council_pdfs(self):
        archive = Path('raw/leicestershire/2026-11-18')
        checks = [(archive / 'Mobile-Library-A-Timetable-Melton.pdf', 4, 'Loughborough',
                   {'Glebe Street', 'Rendell Street', 'Parklands Avenue', 'Ledbury Road',
                    'Badger Court', 'Windleden Court', 'Windsor Road',
                    'Buckingham Drive/Cothelstone Av.'}),
                  (archive / 'Mobile-library-B-timetable-Lutterworth.pdf', 9, 'Kibworth', {'Kiddi Caru Nursery'})]
        for path, page_index, community, names in checks:
            with leicestershire.pdfplumber.open(path) as pdf:
                table = pdf.pages[page_index].extract_tables()[0]
            stops = leicestershire.parse_stop_table(table, str(path))
            self.assertTrue(names <= {stop for village, stop, _, _ in stops if village == community})
        with self.assertRaisesRegex(ValueError, 'Incomplete stop row'):
            leicestershire.parse_stop_table([['Village', 'Stop', 'From', 'To'],
                                              ['', 'Hall', '10:00', '10:30']], 'source')
        with self.assertRaisesRegex(ValueError, 'Incomplete stop row'):
            leicestershire.parse_stop_table([['Village', 'Stop', 'From', 'To'],
                                              ['Example', 'Hall', '10:00', '10:30'],
                                              ['', '', '', ''], ['', 'Other', '11:00', '11:30']], 'source')

    def test_leicestershire_uses_actual_moved_visits_and_flags_conflicts(self):
        source = leicestershire.FILES[0][1]
        with leicestershire.pdfplumber.open(source) as pdf:
            page = pdf.pages[0]
            text = page.crop((0, 0, page.width / 2, page.height)).extract_text()
        runs = leicestershire.parse_visit_runs(text, 2027, str(source))
        visits = {visit for run in runs for visit in run}
        self.assertIn(date(2027, 3, 25), visits)
        self.assertNotIn(date(2027, 3, 29), visits)
        expanded = set()
        for _, interval, start, end, exceptions in leicestershire.visit_rules(runs):
            expanded.update(start + timedelta(days=n) for n in range(0, (end - start).days + 1, interval * 7)
                            if start + timedelta(days=n) not in exceptions)
        self.assertEqual(expanded, visits)
        with self.assertLogs(level='WARNING') as logs:
            runs = leicestershire.parse_visit_runs('following dates Friday 9 April', 2026, 'source')
        self.assertEqual(runs, [[date(2026, 4, 9)]])
        self.assertIn('conflicting weekday', logs.output[0])

    def test_leicestershire_reads_all_2027_source_routes(self):
        with self.assertLogs(level='WARNING'):
            rows = leicestershire.read_timetables(date(2026, 12, 19))
        counts = {mobile: len({row['Route'] for row in rows if row['Mobile name'] == mobile})
                  for mobile in ('Mobile A', 'Mobile B', 'Mobile C')}
        self.assertEqual(counts, {'Mobile A': 11, 'Mobile B': 12, 'Mobile C': 11})
        identities = {(row['Mobile name'], row['Route'], row['Community'], row['Stop']) for row in rows}
        self.assertEqual(len(identities), 254)
        keys = [tuple(row[field] for field in ('Local authority code', 'Mobile name', 'Route',
                                                'Stop', 'Day', 'Arrival')) for row in rows]
        self.assertEqual(len(keys), len(set(keys)))

    def test_staffordshire_follows_all_listed_pages_and_rejects_empty_page(self):
        pages = {
            'mobile-libraries.html': '<a href="?page=2">2</a><a href="?page=1">1</a>'
                                     '<a href="/libraries/mobile-libraries/mobile-1-one">A</a>',
            'mobile-libraries_page1.html': '<a href="/libraries/mobile-libraries/mobile-1-two">B</a>',
            'mobile-libraries_page2.html': '<a href="/libraries/mobile-libraries/mobile-2-three">C</a>',
        }
        def fetch(directory, name, url):
            return pages.get(name, f'route {name}')
        with patch.object(staffordshire, 'save_raw', side_effect=fetch):
            self.assertEqual(set(staffordshire.fetch_routes(Path('raw'))),
                             {'mobile-1-one', 'mobile-1-two', 'mobile-2-three'})
            pages['mobile-libraries_page1.html'] = '<p>Unexpected page</p>'
            with self.assertRaisesRegex(ValueError, 'No Staffordshire routes'):
                staffordshire.fetch_routes(Path('raw'))

    def test_service_coverage_flags_missing_empty_and_unverified(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            services = root / 'services.csv'
            services.write_text(
                'local_authority,has_mobile_service,dataset_slug,confidence,source_url\n'
                'Active missing,Yes,missing,High,https://example.org\n'
                'Active empty,Yes,empty,High,https://example.org\n'
                'Active present,Yes,present,High,https://example.org\n'
                'Needs evidence,No,uncertain,Medium,\n',
                encoding='utf-8')
            (root / 'empty.csv').write_text('stop\n', encoding='utf-8')
            (root / 'present.csv').write_text('stop\nHall\n', encoding='utf-8')
            missing, review = validate.service_coverage(services, root)
            self.assertEqual(missing, ['Active missing: stop dataset missing', 'Active empty: stop dataset empty'])
            self.assertEqual(review, ['Needs evidence'])

    def test_fife_2027_friday_route_two_uses_its_own_dates_despite_pdf_spacing(self):
        source = fife.PDF_SOURCES[1]
        stops = fife.parse_pdf_timetable(
            'raw/fife/2026-12-18/east.pdf', source['vehicle'], source['url'])
        route = [s for s in stops if s['route'].endswith('Friday Route 2')]
        self.assertTrue(route)
        self.assertEqual({(s['start'], s['end'], s['exceptions']) for s in route},
                         {('2027-01-15', '2027-03-26', '')})

    def test_borders_source_dates_match_all_expanded_routes(self):
        for van, url, filename in borders.PDF_SOURCES:
            path = Path('raw/the_scottish_borders/2026-12-18') / filename
            stops = borders.parse_timetable(path.read_bytes(), van, url)
            routes = {s['week_day']: s for s in stops}
            with borders.pdfplumber.open(path) as pdf:
                for page in pdf.pages:
                    for table in page.extract_tables():
                        heading = next((str(row[0]).strip() for row in table
                                        if row[0] and re.search(r'\bweek\s+\d+\b', str(row[0]), re.I)), None)
                        if heading not in routes:
                            continue
                        listed = []
                        for row in table:
                            if len(row) >= 3 and row[1] and row[2]:
                                continue
                            for match in borders.VISIT_DATE_RE.finditer(str(row[0] or '')):
                                month = borders.MONTHS.get(match.group(2).lower())
                                if month:
                                    listed.append(date(2027, month, int(match.group(1))))
                        route = routes[heading]
                        start, end = date.fromisoformat(route['start']), date.fromisoformat(route['end'])
                        exceptions = set(route['exceptions'].split(','))
                        expanded = [start + timedelta(days=n)
                                    for n in range(0, (end - start).days + 1, 14)
                                    if (start + timedelta(days=n)).isoformat() not in exceptions]
                        self.assertEqual(expanded, listed, (van, heading))


if __name__ == '__main__':
    unittest.main()
