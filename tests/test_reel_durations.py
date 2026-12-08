import unittest
from pathlib import Path

from viajes.reel import duracion_estimada, duraciones_escena


class ReelDurationTests(unittest.TestCase):
    def test_dense_scenes_have_readable_timing(self):
        frames = [
            Path("01_hook.jpg"),
            Path("02_oferta.jpg"),
            Path("03_actividades.jpg"),
            Path("04_cta.jpg"),
        ]
        self.assertEqual(duraciones_escena(frames), (3.0, 4.5, 7.0, 5.0))
        self.assertEqual(sum(duraciones_escena(frames)), 19.5)

    def test_estimated_duration_matches_scene_table(self):
        self.assertEqual(duracion_estimada(True), 19.5)
        self.assertEqual(duracion_estimada(False), 12.5)

    def test_unknown_frames_keep_a_readable_default(self):
        self.assertEqual(duraciones_escena([Path("01_foto.jpg")]), (3.5,))


if __name__ == "__main__":
    unittest.main()
