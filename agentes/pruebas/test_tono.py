"""Los colores que salen de una carátula."""
import colorsys
import sys
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(BASE / 'nimbo-centro'), str(BASE / 'taller')]
import tono  # noqa: E402

W = 40


def cover(paint):
    return bytes(v for y in range(W) for x in range(W) for v in paint(x, y))


def hues(rows):
    return [colorsys.rgb_to_hsv(*(int(r['c'][k:k + 2], 16) / 255 for k in (1, 3, 5)))[0] * 360 for r in rows]


class Palette(unittest.TestCase):
    def read(self, paint):
        return tono.palette(cover(paint), W * 3, 3, W, W)

    def test_black_with_fire(self):
        rows = self.read(lambda x, y: (240, 120, 20) if x * y % 7 == 0 else (10, 5, 5))
        self.assertEqual(len(rows), 1)
        self.assertTrue(15 < hues(rows)[0] < 45)

    def test_green(self):
        self.assertTrue(110 < hues(self.read(lambda x, y: (30, 150 + x, 60)))[0] < 150)

    def test_two_and_many(self):
        self.assertEqual(len(self.read(lambda x, y: (220, 30, 60) if x < 20 else (30, 90, 220))), 2)
        self.assertEqual(len(self.read(lambda x, y: tuple(int(255 * c) for c in colorsys.hsv_to_rgb(x / W, .9, .9)))), 4)

    def test_black_and_white(self):
        rows = self.read(lambda x, y: (x * 5,) * 3)
        self.assertEqual(len(rows), 1)

    def test_always_four(self):
        for n in range(1, 5):
            rows = tono.four([{'c': c, 'p': 1 / n} for c in ('#f07d1d', '#1be045', '#1b59e0', '#e01b6a')[:n]])
            self.assertEqual(len(rows), 4)
            self.assertTrue(all(len(c) == 7 and int(c[1:], 16) >= 0 and p > 0 for c, p in rows))
        self.assertEqual(tono.four([]), [])


if __name__ == '__main__':
    unittest.main()
