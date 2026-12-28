#!/usr/bin/env python3
"""El ojo de los gestos: mira por la cámara, reconoce la mano y devuelve la imagen hecha vidriera.

Lo arranca ojo.py en el entorno de MediaPipe y habla con él por tuberías. La imagen vive en memoria y se tira; nada sale del PC.
Con dos cámaras rápidas usa las dos: manda la que mejor ve la mano, y la otra confirma o frena.
"""
import json
import os
import struct
import sys
import threading
import time
from pathlib import Path

import numpy as np

import nimbo_gestos as gestos

CLASS = Path('/sys/class/video4linux')
GLASS = ((0x2f, 0x7d, 0xe0), (0x25, 0xc0, 0xc8), (0x1f, 0xbf, 0x83), (0xf5, 0xb2, 0x1d), (0xff, 0x8f, 0x3b), (0xee, 0x4f, 0x9b), (0x8a, 0x6a, 0xf0))
FAST = 100                       # Mb/s: por debajo, la cámara solo da una imagen diminuta y a tirones


def cameras(root=CLASS):
    """[(ruta, nombre, rápida)] de las cámaras que hay, primero las rápidas."""
    found = []
    for node in sorted(root.glob('video*'), key=lambda p: int(p.name[5:])):
        try:
            if (node / 'index').read_text().strip() != '0':
                continue
            name = (node / 'name').read_text().strip().split(':')[0]
        except (OSError, ValueError):
            continue
        try:
            fast = float((node / 'device/../speed').read_text()) >= FAST
        except (OSError, ValueError):
            fast = True
        found.append(('/dev/' + node.name, name, fast))
    return sorted(found, key=lambda c: not c[2])


class Camera(threading.Thread):
    """Lee siempre el último fotograma, para que la imagen no llegue tarde."""

    def __init__(self, path, name):
        super().__init__(daemon=True)
        self.path, self.name_, self.frame, self.count, self.dead, self.stop, self.pace = path, name, None, 0, '', False, 1 / 30
        self.start()

    def run(self):
        import cv2
        cap = cv2.VideoCapture(self.path, cv2.CAP_V4L2)
        try:
            if not cap.isOpened():
                self.dead = 'ocupada'
                return
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'MJPG'))
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 360)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            last, bad = time.monotonic(), 0
            while not self.stop:
                good, frame = cap.read()
                if not good:
                    bad += 1
                    if bad > 5:
                        self.dead = 'ocupada' if not self.count else 'perdida'
                        return
                    time.sleep(.1)
                    continue
                now, bad = time.monotonic(), 0
                self.pace, last = self.pace * .9 + (now - last) * .1, now
                self.frame, self.count = frame, self.count + 1
        finally:
            cap.release()


class Vidriera:
    """La imagen en trozos de vidrio con su plomo. Lo que se mueve se enciende; la mano se ve a través."""

    def __init__(self, wide, high, cell, seed=7):
        import cv2
        self.cv, self.size = cv2, (wide, high)
        rng = np.random.default_rng(seed)
        ys, xs = np.mgrid[cell / 2:high:cell, cell / 2:wide:cell]
        seeds = np.full((high, wide), 255, np.uint8)
        seeds[np.clip(ys + rng.uniform(-.42, .42, ys.shape) * cell, 0, high - 1).astype(int), np.clip(xs + rng.uniform(-.42, .42, xs.shape) * cell, 0, wide - 1).astype(int)] = 0
        _, labels = cv2.distanceTransformWithLabels(seeds, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
        self.labels, self.flat, self.n = labels, labels.ravel(), int(labels.max()) + 1
        self.count = np.maximum(1, np.bincount(self.flat, minlength=self.n))[:, None]
        edge = np.zeros((high, wide), np.uint8)
        edge[:, 1:] |= labels[:, 1:] != labels[:, :-1]
        edge[1:] |= labels[1:] != labels[:-1]
        if cell > 15:
            edge = cv2.dilate(edge, np.ones((2, 2), np.uint8))
        self.lead = edge.astype(bool)
        self.shine = np.roll(self.lead, (1, 1), (0, 1)) & ~self.lead
        self.tint = np.array(GLASS, np.float32)[rng.integers(0, len(GLASS), self.n)][:, ::-1]
        self.before, self.glow, self.range = None, np.zeros((self.n, 1), np.float32), None

    def fit(self, frame):
        """Del revés, como un espejo, y recortada a la forma del cristal."""
        wide, high = self.size
        h, w = frame.shape[:2]
        k = max(wide / w, high / h)
        cw, ch = min(w, round(wide / k)), min(h, round(high / k))
        cut = frame[(h - ch) // 2:(h + ch) // 2, (w - cw) // 2:(w + cw) // 2]
        return self.cv.flip(self.cv.resize(cut, (wide, high), interpolation=self.cv.INTER_AREA), 1)

    def paint(self, frame, hands=()):
        cv = self.cv
        view = self.fit(frame)
        low, high = np.percentile(view[::6, ::6], (3, 97))
        self.range = (low, high) if self.range is None else (self.range[0] * .9 + low * .1, self.range[1] * .9 + high * .1)
        gain = min(3.2, 225 / max(30, self.range[1] - self.range[0]))              # en una habitación oscura también se ve
        view = cv.convertScaleAbs(np.clip(view.astype(np.int16) - int(self.range[0]), 0, 255).astype(np.uint8), alpha=gain, beta=10)
        mean = np.stack([np.bincount(self.flat, view[..., k].ravel(), self.n) for k in range(3)], 1).astype(np.float32) / self.count
        moved = np.abs(mean - self.before).mean(1, keepdims=True) / 34 if self.before is not None else 0
        self.before = mean
        self.glow = np.maximum(self.glow * .84, np.clip(moved, 0, 1))
        light = mean.mean(1, keepdims=True)
        glass = (light + (mean - light) * 1.8) * .62 + self.tint * (light / 135) * .42 + self.glow * np.array((60, 120, 150), np.float32)
        out = cv.addWeighted(np.clip(glass, 0, 255).astype(np.uint8)[self.labels], .76, view, .24, 0)
        if hands:                                                              # por donde está la mano el vidrio es transparente
            clear = np.zeros(view.shape[:2], np.uint8)
            for points in hands:
                spots = (np.array(points) * self.size).astype(np.int32)
                cv.fillConvexPoly(clear, cv.convexHull(spots), 255)
            wide = max(3, self.size[1] // 9) | 1
            clear = cv.blur(cv.dilate(clear, np.ones((wide, wide), np.uint8)), (wide, wide))[..., None].astype(np.float32) / 255 * .8
            out = (out * (1 - clear) + np.minimum(255, view * 1.15 + 14) * clear).astype(np.uint8)
            lead = self.lead & (clear[..., 0] < .4)
        else:
            lead = self.lead
        out[self.shine] = np.minimum(255, out[self.shine].astype(np.int16) + 34)
        out[lead] = (40, 32, 18)
        return out


def judge(views):
    """De lo que ve cada cámara, quién manda y cuánta confianza hay. views: [(manos, postura)], la que mandaba primero.

    Devuelve (índice, postura, confianza): menos de 1 si las dos coinciden; sin postura si se contradicen."""
    seen = [k for k, (hands, _) in enumerate(views) if hands]
    if not seen:
        return 0, '', 1.0
    best = max(seen, key=lambda k: (bool(views[k][1]), max(map(gestos.span, views[k][0])) * (1.25 if k == 0 else 1)))
    name = views[best][1]
    others = [views[k][1] for k in seen if k != best and views[k][1]]
    mirror = {'siguiente', 'anterior'}
    if name and others:
        if others[0] == name:
            return best, name, .6
        if not {name, others[0]} <= mirror:                  # desde otro lado, señalar puede verse al revés: ahí decide la que manda
            return best, '', 1.0
    return best, name, 1.0


class Eye:
    def __init__(self, out):
        self.out, self.asked, self.size, self.photo, self.over = out, [], (240, 136), None, False
        self.glass = Vidriera(*self.size, 9)
        self.cams, self.nets, self.lead, self.slow = [], {}, 0, []
        self.reader, self.mouse, self.air = gestos.Reader(), gestos.Mouse(), False
        self.pinch = gestos.Pinch()
        threading.Thread(target=self.listen, daemon=True).start()

    def listen(self):
        for line in sys.stdin:
            try:
                self.asked.append(json.loads(line))
            except ValueError:
                pass
        self.over = True                                     # quien me arrancó se ha ido: yo también

    def send(self, info, image=None):
        body = json.dumps(info).encode()
        data = b'' if image is None else image.tobytes()
        self.out.write(b'OJO1' + struct.pack('<III', len(body), *(self.size if data else (0, 0))) + body + data)
        self.out.flush()

    def look(self, camera, now):
        import cv2
        import mediapipe
        if camera not in self.nets:
            self.nets[camera] = mediapipe.solutions.hands.Hands(max_num_hands=2, model_complexity=0, min_detection_confidence=.62, min_tracking_confidence=.52)
        frame = camera.frame
        h, w = frame.shape[:2]
        found = self.nets[camera].process(cv2.cvtColor(cv2.resize(frame, (424, round(424 * h / w))), cv2.COLOR_BGR2RGB)).multi_hand_landmarks or []
        hands = [[(p.x * w / h, p.y) for p in f.landmark] for f in found]
        hands = sorted((x for x in hands if gestos.span(x) > .09), key=gestos.span, reverse=True)      # las manos del fondo no mandan
        name = 'corazon' if len(hands) > 1 and gestos.heart(hands[0], hands[1]) else gestos.pose(hands[0]) if hands else ''
        return hands, name

    def plug(self, now):
        """Las cámaras que haya. La segunda entra cuando la primera ya va bien, y solo si es rápida."""
        for cam in [c for c in self.cams if c.dead]:
            self.cams.remove(cam)
            self.nets.pop(cam, None)
        rows = cameras()
        self.slow = [n for _, n, fast in rows if not fast]
        busy = {c.path for c in self.cams}
        if len(self.cams) < 2 and all(c.count > 20 for c in self.cams):
            row = next((r for r in rows if r[0] not in busy and (r[2] or not self.cams)), None)
            if row:
                self.cams.append(Camera(row[0], row[1]))
        return rows

    def run(self):
        import nimbo_extras
        check, seen, done, views, turn, cost = 0.0, 0.0, {}, {}, 0, .02
        while not self.over:
            now = time.monotonic()
            for ask in self.asked[:]:
                self.asked.remove(ask)
                if 'talla' in ask and tuple(ask['talla'][:2]) != self.size:
                    self.size = tuple(ask['talla'][:2])
                    self.glass = Vidriera(*self.size, ask['talla'][2])
                if 'foto' in ask:
                    self.photo = ask['foto']
            if now > check:
                check = now + 3
                rows = self.plug(now)
                self.air = nimbo_extras.on('raton') and not gestos.missing_mouse()
                if not rows:
                    self.send({'mal': 'No encuentro ninguna cámara'})
                elif not any(c.count for c in self.cams):
                    dead = [c for c in self.cams if c.dead]
                    if dead:
                        self.send({'mal': 'La cámara la está usando otro programa'})
            live = [c for c in self.cams if c.count]
            if not live:
                time.sleep(.1)
                continue
            fresh = [c for c in live if done.get(c) != c.count]
            if not fresh:
                time.sleep(.004)
                continue
            turn += 1
            awake = now - seen < 3
            for cam in fresh:                                  # sin manos a la vista, se busca una de cada tres veces
                done[cam] = cam.count
                if awake or turn % 3 == 0:
                    views[cam] = (*self.look(cam, now), now)
            rows = [(views[c][0], views[c][1]) if c in views and now - views[c][2] < .3 else ([], '') for c in live]
            first = min(self.lead, len(live) - 1)
            order_ = [first] + [k for k in range(len(live)) if k != first]
            best, name, sure = judge([rows[k] for k in order_])
            best = order_[best]
            hands = rows[best][0]
            if hands:
                seen = now
                if best != self.lead:
                    self.lead, self.reader = best, gestos.Reader()
                    self.pinch.rebase()
            cam = live[min(self.lead, len(live) - 1)]
            points, order = hands[0] if hands else None, ''
            if self.air:
                self.mouse.move(points, now)                    # el modo ratón sustituye a los gestos sueltos
            else:
                had = self.pinch.on and self.pinch.moved
                held = self.pinch.see(points, now) and name != 'corazon'
                if had or held and self.pinch.moved:
                    self.reader.hush(now)
                    name = ''
                else:
                    order = self.reader.see(points, now, name if not held or name == 'circulo' else '', sure)
            h, w = cam.frame.shape[:2]
            wide, high = self.size
            k = max(wide / w, high / h)
            shown = [[(round(.5 + (.5 - x * h / w) * w * k / wide, 4), round(.5 + (y - .5) * h * k / high, 4)) for x, y in p] for p in hands]
            info = {'manos': shown, 'postura': name, 'lleno': round(self.reader.full, 2), 'orden': order, 'camaras': len(live), 'lentas': self.slow, 'seguras': sure < 1, 'pinza': {'n': self.pinch.n, 'on': self.pinch.on, 'va': self.pinch.moved, 'x': round(self.pinch.x, 3), 'y': round(self.pinch.y, 3)}, 'ms': round(cost * 1000)}
            if self.photo:
                info['foto'] = self.portrait(cam.frame, self.photo)
                self.photo = None
            import cv2
            self.send(info, cv2.cvtColor(self.glass.paint(cam.frame, shown), cv2.COLOR_BGR2BGRA))
            spent = time.monotonic() - now
            cost = cost * .9 + spent * .1
            goal = max(.034 if awake else .062, cost * 1.35)        # en un PC lento baja el ritmo antes que atragantarse
            time.sleep(max(.001, goal - spent))
        for cam in self.cams:
            cam.stop = True
        for cam in self.cams:
            cam.join(2)

    @staticmethod
    def portrait(frame, path):
        """El retrato, solo en vidrio: la foto de verdad no se guarda."""
        import cv2
        art = Vidriera(1600, 900, 26)
        image = art.paint(cv2.resize(frame, (1600, 900), interpolation=cv2.INTER_CUBIC))
        return path if cv2.imwrite(path, image) else ''


if __name__ == '__main__':
    real = os.fdopen(os.dup(1), 'wb')
    os.dup2(2, 1)                                            # las bibliotecas escriben por su cuenta: que no se cuelen entre las imágenes
    eye = Eye(real)
    try:
        eye.run()
    except BrokenPipeError:
        pass
