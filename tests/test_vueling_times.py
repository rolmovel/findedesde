import unittest
from datetime import date
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

from viajes.aerolineas import _salida_local
from viajes.landing import _url_skyscanner


class VuelingLocalTimeTests(unittest.TestCase):
    def test_winter_times_are_converted_to_origin_timezone(self):
        self.assertEqual(
            _salida_local("2027-01-15T15:45:00", "BCN").strftime("%Y-%m-%d %H:%M"),
            "2027-01-15 16:45",
        )
        self.assertEqual(
            _salida_local("2027-01-18T09:40:00", "BSL").strftime("%Y-%m-%d %H:%M"),
            "2027-01-18 10:40",
        )

    def test_summer_uses_daylight_saving_time(self):
        self.assertEqual(
            _salida_local("2027-07-15T15:45:00", "BCN").strftime("%H:%M"),
            "17:45",
        )

    def test_unknown_airport_does_not_publish_an_unconverted_time(self):
        self.assertIsNone(_salida_local("2027-01-15T15:45:00", "XXX"))

    def test_skyscanner_url_prefills_route_dates_and_direct_filter(self):
        offer = SimpleNamespace(
            origen="BCN",
            destino_iata="BSL",
            fecha_ida="2027-01-15",
            fecha_vuelta="2027-01-18",
        )
        url = _url_skyscanner(offer)
        parsed = urlparse(url)
        self.assertEqual(
            parsed.path,
            "/transport/flights/bcn/bsl/270115/270118/",
        )
        params = parse_qs(parsed.query)
        self.assertEqual(params["market"], ["ES"])
        self.assertEqual(params["locale"], ["es-ES"])
        self.assertEqual(params["preferdirects"], ["true"])
        self.assertEqual(params["rtn"], ["1"])


if __name__ == "__main__":
    unittest.main()
