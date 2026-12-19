import os
import tempfile
import unittest

from scripts import kent
from scripts.kent import build_records
from scripts.geocoder import Geocoder
from unittest.mock import patch


class KentLocationTests(unittest.TestCase):
    def test_missing_stop_page_does_not_replace_dataset(self):
        listing = '<a href="service.page?id=example">Example</a>'
        with tempfile.TemporaryDirectory() as temp:
            previous = os.getcwd()
            try:
                os.chdir(temp)
                with (patch.object(kent, 'fetch_url', side_effect=[listing, None]),
                      patch.object(kent, 'Geocoder'),
                      patch.object(kent.time, 'sleep'),
                      patch.object(kent, 'write_csv') as write):
                    with self.assertRaisesRegex(ValueError, 'stop page could not be fetched'):
                        kent.run()
                    write.assert_not_called()
            finally:
                os.chdir(previous)

    def test_uses_documented_landmark_when_there_is_no_council_postcode(self):
        record = {
            'id': 'example', 'community': 'Bidborough', 'stop': 'Village Hall', 'postcode': '',
            'frequency': 2, 'vehicle': 'Mobile', 'route': 'Route', 'address': 'Village Hall',
            'day': 'Monday', 'type': 'Public', 'start': '10:00', 'end': '10:30',
            'first_date': '2026-12-14', 'exceptions': '', 'url': 'https://example.org',
        }
        reference = {'source': 'osm_search', 'source_url': 'https://www.openstreetmap.org/way/1',
                     'geox': 0.23496, 'geoy': 51.16975}
        geocoder = Geocoder.__new__(Geocoder)
        geocoder.bboxes, geocoder.manual_pins, geocoder._postcode_results = {}, {}, {}
        geocoder.reference_stops = {'kent::bidborough::villagehall': reference}
        row = build_records([record], geocoder)[0]
        self.assertEqual((row['GeoX'], row['GeoY']), (0.23496, 51.16975))
        record['postcode'] = 'TN3 0XD'
        with patch.object(geocoder, '_lookup_postcode') as lookup:
            row = build_records([record], geocoder)[0]
            lookup.assert_not_called()
        self.assertEqual((row['GeoX'], row['GeoY']), (0.23496, 51.16975))


if __name__ == '__main__':
    unittest.main()
