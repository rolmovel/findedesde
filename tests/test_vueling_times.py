import unittest
from datetime import date
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

from viajes.aerolineas import _salida_local
from viajes.core import Config, Oferta
from viajes.landing import _url_skyscanner, escribir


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

    def test_vueling_bridge_routes_android_to_prefilled_skyscanner(self):
        meta = json.loads(
            Path("docs/ofertas/BCN-BSL-2027-01-15/oferta.json")
            .read_text(encoding="utf-8")
        )
        offer = Oferta.desde_dict(meta)
        with tempfile.TemporaryDirectory() as tmp:
            escribir(offer, Config.cargar(None), Path(tmp), subcarpeta="",
                     sin_fotos=True)
            bridge = (Path(tmp) / "vuelo.html").read_text(encoding="utf-8")
            landing = (Path(tmp) / "index.html").read_text(encoding="utf-8")

        self.assertIn("location.replace(s)", bridge)
        self.assertIn("bcn/bsl/270115/270118", bridge)
        self.assertNotIn("Busca estos datos", bridge)
        self.assertIn("Buscar vuelo en Skyscanner", landing)
        self.assertIn('href="vuelo.html?v=skyscanner-1"', landing)
        self.assertIn('cta.setAttribute("data-umami-event","vuelo-skyscanner")',
                      landing)

    def test_ryanair_bridge_has_valid_script_and_meta_in_head(self):
        offer = Oferta(
            origen="MAD", origen_nombre="Madrid", destino_iata="MLA",
            destino="Malta", pais="Malta", fecha_ida="2027-01-29",
            hora_ida="21:35", vuelo_ida="FR5382", precio_ida=22.21,
            fecha_vuelta="2027-02-01", hora_vuelta="21:45",
            vuelo_vuelta="FR268", precio_vuelta=22.99, noches=3,
            total=45.2,
            enlace="https://www.ryanair.com/es/es/trip/flights/select?originIata=MAD&destinationIata=MLA",
        )
        with tempfile.TemporaryDirectory() as tmp:
            escribir(offer, Config.cargar(None), Path(tmp), subcarpeta="",
                     sin_fotos=True)
            bridge = (Path(tmp) / "vuelo.html").read_text(encoding="utf-8")

        self.assertNotIn("var s=;", bridge)
        self.assertIn('var s="https://www.skyscanner.net/', bridge)
        self.assertIn("location.replace(u)", bridge)
        self.assertIn('</title><meta http-equiv="refresh"', bridge)


if __name__ == "__main__":
    unittest.main()
