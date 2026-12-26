"""Los habitantes y la canción que suena."""
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import habitantes_musica as m  # noqa: E402
from habitantes_mundo import Dweller  # noqa: E402
from habitantes_vida import Life  # noqa: E402

AREA = (0, 0, 1366, 768)


def crowd(n=3):
    people = []
    for k in range(n):
        who = Dweller(f'vecino{k}', 'robot', AREA, color='#1fbf83', name=f'N{k}')
        who.x, who.y, who.support, who.state = 300 + 200 * k, 700, (0, 1366, 700, -1), 'quieto'
        people.append(who)
    return people


class Song(unittest.TestCase):
    def test_tidy(self):
        self.assertEqual(m.tidy('Rammstein - Sonne (Official Video)', 'Rammstein'), 'Sonne')
        self.assertLessEqual(len(m.tidy('x' * 90)), 36)
        self.assertEqual(m.singer('Queen - Topic'), 'Queen')
        self.assertEqual(m.song('', 'Alguien'), {})

    def test_style(self):
        for artist, kind in (('Rammstein', 'rock'), ('Karol G', 'latino'), ('Ludovico Einaudi', 'suave'), ('Nadie Conocido', 'normal'), ('Camarón', 'flamenco')):
            self.assertEqual(m.style('Algo', artist), kind)

    def test_browser_is_private(self):
        self.assertEqual(m.heard('Playing\tchromium.instance1\tAlgo mío\tYo'), (True, {}))
        self.assertEqual(m.heard('Paused\tspotify\tA\tB'), (False, {}))
        self.assertEqual(m.heard('Playing\tspotify\tSonne\tRammstein')[1]['estilo'], 'rock')

    def test_every_line_fits(self):
        for kind in ('Rammstein', 'Avicii', 'Shakira', 'Estopa', 'Eminem', 'Chopin', 'Otros'):
            for radio in (False, True):
                now = m.song('Un título {raro} de verdad', kind, radio)
                for chat in m.chats(now):
                    self.assertTrue(all(chat) and not any('{t}' in s or '{a}' in s for s in chat))
                for _ in range(30):
                    self.assertTrue(m.alone(now, random) and m.opening(now, random))

    def test_dance_then_back(self):
        life, people = Life(random.Random(3)), crowd()
        now = m.song('Sonne', 'Rammstein')
        life.mood = {'musica': True, 'cancion': now, 'estilo': 'rock'}
        self.assertTrue(life.song_changed(people, {}, now))
        self.assertEqual([s.kind for s in life.scenes], ['baile'])
        self.assertTrue(any('Sonne' in w.message for w in people))
        life.step(.05, people, lambda a: [(0, 1366, 700, -1)])
        self.assertTrue(all(w.pose == 'baila' for w in people))
        life.mood = {'musica': False, 'cancion': {}}
        life.step(.05, people, lambda a: [(0, 1366, 700, -1)])
        self.assertFalse(life.scenes)
        self.assertTrue(all(w.scene is None for w in people))

    def test_focus_is_quiet(self):
        life, people = Life(random.Random(3)), crowd()
        life.mood = {'foco': True}
        self.assertTrue(life.song_changed(people, {}, m.song('Sonne')))
        self.assertFalse(any(w.message for w in people))


if __name__ == '__main__':
    unittest.main()
