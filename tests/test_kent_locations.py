import unittest

from scripts.kent import build_records


class KentLocationTests(unittest.TestCase):
    def test_uses_documented_landmark_when_there_is_no_council_postcode(self):
        record = {
            'id': 'example', 'community': 'Bidborough', 'stop': 'Village Hall', 'postcode': '',
            'frequency': 2, 'vehicle': 'Mobile', 'route': 'Route', 'address': 'Village Hall',
            'day': 'Monday', 'type': 'Public', 'start': '10:00', 'end': '10:30',
            'first_date': '2026-12-14', 'exceptions': '', 'url': 'https://example.org',
        }
        reference = {'source': 'osm_search', 'source_url': 'https://www.openstreetmap.org/way/1',
                     'geox': 0.23496, 'geoy': 51.16975}
        cache = {'kent::bidborough::villagehall': reference}
        row = build_records([record], cache)[0]
        self.assertEqual((row['GeoX'], row['GeoY']), (0.23496, 51.16975))
        record['postcode'] = 'TN3 0XD'
        cache['TN3 0XD'] = [51.17, 0.23]
        row = build_records([record], cache)[0]
        self.assertEqual((row['GeoX'], row['GeoY']), (0.23, 51.17))


if __name__ == '__main__':
    unittest.main()
