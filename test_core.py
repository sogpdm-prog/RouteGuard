import unittest
from routeguard_core import parse_osrm, distance_to_route_m, evaluate_route, weather_factor, valid_coord

class RouteTests(unittest.TestCase):
    def test_parse(self):
        data = {"code": "Ok", "routes": [{"geometry": {"coordinates": [[127,37],[127.1,37.1]]},
                "distance": 100, "duration": 30}]}
        self.assertEqual(parse_osrm(data)[0]["points"][0], [37,127])
    def test_no_route(self):
        with self.assertRaises(ValueError):
            parse_osrm({"code": "NoRoute"})
    def test_distance(self):
        self.assertLess(distance_to_route_m((37,127.05), [(37,127),(37,127.1)]), 1)
        self.assertGreater(distance_to_route_m((37.1,127.05), [(37,127),(37,127.1)]), 9000)
    def test_risk(self):
        score, nearby = evaluate_route([(37,127),(37,127.1)],
            [{"lat":37,"lon":127.05,"count":2,"severity":3}], {"precipitation":1})
        self.assertAlmostEqual(score, 7.5)
        self.assertEqual(len(nearby), 1)
    def test_coordinates(self):
        self.assertTrue(valid_coord(37,127))
        self.assertFalse(valid_coord(float("nan"),127))
        self.assertEqual(weather_factor(None), 1)

if __name__ == "__main__":
    unittest.main()