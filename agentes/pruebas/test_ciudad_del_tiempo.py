"""«Tu día» mira el tiempo de tu ciudad, no de una escrita a mano."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path(__file__).resolve().parents[2] / 'nimbo-centro')]
import cielo_motor
import datos


class Ciudad(unittest.TestCase):
    def test_pregunta_por_la_primera_de_tus_ciudades(self):
        asked = []
        reply = mock.Mock(json=lambda: {'hourly': {'time': [], 'temperature_2m': [], 'precipitation_probability': [], 'weather_code': []}})
        with mock.patch.object(cielo_motor, 'places', lambda: [{'nombre': 'Vigo', 'lat': 42.24, 'lon': -8.72}]), \
                mock.patch.object(datos.requests, 'get', lambda url, params, timeout: asked.append(params) or reply):
            self.assertEqual(datos.hourly(), [])
        self.assertEqual((asked[0]['latitude'], asked[0]['longitude'], asked[0]['timezone']), (42.24, -8.72, 'auto'))


if __name__ == '__main__':
    unittest.main()
