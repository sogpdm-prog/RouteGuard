import unittest
from routeguard_core import risk_style, caution_messages, weather_cautions

class CautionTests(unittest.TestCase):
    def test_levels(self):
        self.assertEqual(risk_style({"deaths": 1, "serious": 0})[0], "#dc2626")
        self.assertEqual(risk_style({"deaths": 0, "serious": 2})[0], "#ea580c")
        self.assertEqual(risk_style({"deaths": 0, "serious": 0})[0], "#ca8a04")
        self.assertEqual(risk_style({"severity": 5})[0], "#dc2626")
    def test_categories(self):
        self.assertIn("어린이", caution_messages({"category": "보행어린이"})[0])
        self.assertIn("자전거", caution_messages({"category": "자전거"})[0])
        self.assertTrue(caution_messages({}))
    def test_weather(self):
        self.assertEqual(weather_cautions(None), [])
        self.assertEqual(len(weather_cautions({"temperature_2m": -2, "snowfall": 1})), 2)

if __name__ == "__main__":
    unittest.main()
