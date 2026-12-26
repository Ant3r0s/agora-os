"""La bandeja: un cristal en el borde izquierdo donde se sueltan cosas de cualquier programa para sacarlas juntas en otro.

Los archivos no se copian ni se mueven: se guarda dónde están. Los textos y las fotos sueltas sí se guardan aquí.
"""
import contextlib
import os
import re
import secrets
import time
from pathlib import Path

from PyQt6 import sip
from PyQt6.QtCore import QByteArray, QMimeData, QPoint, QPointF, QRectF, QSize, Qt, QTimer, QUrl
from PyQt6.QtGui import QColor, QDrag, QImage, QImageReader, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PyQt6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

import asoma
import casa
import vitral
from casa import button, label

STORE, BOOK = casa.HOME / '.local/share/nimbo-bandeja', casa.STATE / 'bandeja.json'
MOST, WIDE = 40, 264


# ---------- lo que hay dentro ----------
class Montón:
    def __init__(self):
        raw = casa.read_json(BOOK, {'hay': [], 'antes': []})
        self.rows, self.old = [r for r in raw['hay'] if isinstance(r, dict) and r.get('kind')], raw['antes']

    def save(self):
        casa.write_json(BOOK, {'hay': self.rows, 'antes': self.old})

    def add(self, rows):
        """Lo repetido no entra dos veces. Devuelve cuántas cosas nuevas hay."""
        have, new = {(r['kind'], r['what']) for r in self.rows}, 0
        for r in rows:
            if (r['kind'], r['what']) not in have and len(self.rows) < MOST:
                have.add((r['kind'], r['what']))
                self.rows.append({'id': secrets.token_hex(5), 'at': time.time(), **r})
                new += 1
        if new:
            self.save()
        return new

    def drop(self, ident):
        self.forget([r for r in self.rows if r['id'] == ident])
        self.rows = [r for r in self.rows if r['id'] != ident]
        self.save()

    def empty(self):
        """Se vacía, y lo de antes se guarda por si acaso hasta la próxima vez."""
        if self.rows:
            self.forget(self.old)
            self.old, self.rows = self.rows, []
            self.save()

    def back(self):
        self.rows, self.old = self.old + self.rows, []
        self.save()

    @staticmethod
    def forget(rows):
        for r in rows:
            for p in (r.get('what') if r.get('kind') == 'foto' else '', r.get('file', '')):
                if p and Path(p).parent == STORE:        # solo lo que guardé yo
                    with contextlib.suppress(OSError):
                        os.unlink(p)


def keep_file(name, data):
    STORE.mkdir(parents=True, exist_ok=True, mode=0o700)
    base, end = os.path.splitext(re.sub(r'[/\\\0\n]+', ' ', name).strip()[:70] or 'foto')
    path, k = STORE / (base + end), 2
    while path.exists():
        path, k = STORE / f'{base} {k}{end}', k + 1
    if isinstance(data, QImage):
        data.save(str(path), 'PNG')
    else:
        path.write_text(data)
    path.chmod(0o600)
    return str(path)


def read(mime):
    """Lo que trae un arrastre o el portapapeles."""
    urls = mime.urls() if mime.hasUrls() else []
    files = [u.toLocalFile() for u in urls if u.isLocalFile() and os.path.exists(u.toLocalFile())]
    if files:
        return [{'kind': 'archivo', 'what': f, 'name': os.path.basename(f.rstrip('/')) or f} for f in files]
    if mime.hasImage():
        image = QImage(mime.imageData())
        if not image.isNull():
            path = keep_file(time.strftime('Foto %Y-%m-%d %H.%M.%S.png'), image)
            return [{'kind': 'foto', 'what': path, 'name': os.path.basename(path)}]
    links = [u.toString() for u in urls if u.scheme() in ('http', 'https')]
    if links:
        said = mime.text().strip()
        return [{'kind': 'enlace', 'what': u, 'name': said if said and said != u and len(links) == 1 and '\n' not in said else u} for u in links]
    text = mime.text().strip() if mime.hasText() else ''
    if re.fullmatch(r'https?://\S+', text):
        return [{'kind': 'enlace', 'what': text, 'name': text}]
    return [{'kind': 'texto', 'what': text[:200000], 'name': ' '.join(text.split())[:120]}] if text else []


def wanted(mime):
    return mime.hasUrls() or mime.hasImage() or mime.hasText()


def pack(rows):
    """Todo junto para otro programa. Si van archivos y textos a la vez, los textos van también como archivo: que no se pierda ninguno."""
    mime, urls, words = QMimeData(), [], []
    files = any(r['kind'] in ('archivo', 'foto') for r in rows)
    for r in rows:
        if r['kind'] in ('archivo', 'foto'):
            if os.path.exists(r['what']):
                urls.append(QUrl.fromLocalFile(r['what']))
        elif r['kind'] == 'enlace':
            urls.append(QUrl(r['what'])) if not files else None
            words.append(r['what'])
        else:
            words.append(r['what'])
        if files and r['kind'] in ('texto', 'enlace'):
            if not r.get('file') or not os.path.exists(r['file']):
                r['file'] = keep_file(' '.join(re.sub(r'https?://|[^\w\s.-]', ' ', r['name']).split()[:5])[:40] + '.txt', r['what'] + '\n')
            urls.append(QUrl.fromLocalFile(r['file']))
    if urls:
        mime.setUrls(urls)
        if files:
            mime.setData('x-special/gnome-copied-files', QByteArray(('copy\n' + '\n'.join(u.toString(QUrl.ComponentFormattingOption.FullyEncoded) for u in urls)).encode()))
    if words:
        mime.setText('\n\n'.join(words))
    if len(rows) == 1 and rows[0]['kind'] == 'foto':
        image = QImage(rows[0]['what'])
        if not image.isNull():
            mime.setImageData(image)
    return mime


# ---------- las piezas ----------
class Tirable(QFrame):
    """Algo que se saca arrastrando."""

    def __init__(self, pane, rows):
        super().__init__()
        self.pane, self.rows, self.start = pane, rows, None
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def mousePressEvent(self, event):
        self.start = event.position() if event.button() == Qt.MouseButton.LeftButton else None

    def mouseMoveEvent(self, event):
        if self.start is None or (event.position() - self.start).manhattanLength() < 10:
            return
        self.start = None
        rows = self.rows()
        mime = pack(rows)
        if not mime.formats():
            return self.pane.tell('Ese archivo ya no está donde estaba.')
        drag = QDrag(self)
        drag.setMimeData(mime)
        pm = self.grab()
        drag.setPixmap(pm)
        drag.setHotSpot(QPoint(20, 16))
        self.pane.dragging = True
        try:
            drag.exec(Qt.DropAction.CopyAction)          # siempre copia: el original no se mueve de donde está
        finally:
            if not sip.isdeleted(self.pane):
                self.pane.dragging = False
        return None

    def mouseReleaseEvent(self, _event):
        self.start = None


class Pieza(Tirable):
    def __init__(self, pane, row):
        super().__init__(pane, lambda: [row])
        self.row = row
        self.setObjectName('card')
        line = QHBoxLayout(self)
        line.setContentsMargins(8, 6, 4, 6)
        line.setSpacing(8)
        pic = QLabel()
        pic.setFixedSize(34, 34)
        pic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pic.setPixmap(self.picture())
        line.addWidget(pic)
        gone = row['kind'] in ('archivo', 'foto') and not os.path.exists(row['what'])
        name = label(self.fontMetrics().elidedText(row['name'], Qt.TextElideMode.ElideMiddle if row['kind'] == 'archivo' else Qt.TextElideMode.ElideRight, 140), 'muted' if gone else '')
        line.addWidget(name, 1)
        line.addWidget(button('✕', lambda: pane.owner.drop(row['id']), 'Quitar de la bandeja. El archivo no se borra' if row['kind'] == 'archivo' else 'Quitar de la bandeja'))
        self.setToolTip('Ya no está donde estaba' if gone else row['what'][:400])
        self.setAccessibleName(row['name'])

    def picture(self):
        ratio, kind, path = self.devicePixelRatioF(), self.row['kind'], self.row['what']
        side = round(32 * ratio)
        if kind in ('archivo', 'foto') and os.path.isfile(path):
            reader = QImageReader(path)
            size = reader.size()
            if reader.canRead() and size.isValid() and size.width() * size.height() < 60e6:
                reader.setScaledSize(size.scaled(QSize(side, side), Qt.AspectRatioMode.KeepAspectRatio))
                pm = QPixmap.fromImage(reader.read())
                if not pm.isNull():
                    pm.setDevicePixelRatio(ratio)
                    return pm
            with contextlib.suppress(Exception):
                from archivos_piezas import Fila, picture
                return picture(Fila.of(path), 32, ratio)
        pm = QPixmap(side, side)
        pm.setDevicePixelRatio(ratio)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = {'texto': '#f5b21d', 'enlace': '#25c0c8', 'foto': '#ff8f6b'}.get(kind, '#5a8df0')
        a, b, c, d = QPointF(5, 3), QPointF(27, 3), QPointF(27, 29), QPointF(5, 29)
        for pts, light in (((a, b, d), 118), ((b, c, d), 100)):
            p.setPen(QPen(QColor(255, 255, 255, 170), 1))
            p.setBrush(QColor(color).lighter(light))
            p.drawPolygon(QPolygonF(pts))
        if kind == 'archivo' and os.path.isdir(path):
            p.setBrush(QColor(255, 255, 255, 90))
            p.drawRect(QRectF(5, 3, 11, 6))
        p.end()
        return pm


def glassy(widget, radius=20):
    p = QPainter(widget)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    r, night = QRectF(widget.rect()).adjusted(1, 1, -1, -1), vitral.dark()
    path = QPainterPath()
    path.addRoundedRect(r, radius, radius)
    p.setClipPath(path)
    p.fillPath(path, QColor('#143645' if night else '#f6faf7'))
    p.setPen(QPen(QColor(255, 255, 255, 60), 1))
    w, h = r.width(), r.height()
    for color, tri in (('#f5b21d', ((0, 0), (w * .6, 0), (0, 70))), ('#25c0c8', ((w * .6, 0), (w, 0), (w, 90))), ('#ff8f6b', ((0, h), (w * .55, h), (0, h - 60))), ('#9b6be0', ((w, h), (w * .55, h), (w, h - 44)))):
        c = QColor(color)
        c.setAlpha(70)
        p.setBrush(c)
        p.drawPolygon(QPolygonF([QPointF(*q) for q in tri]))
    p.setClipping(False)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor('#3d6474' if night else '#b9cdcb'), 1.4))
    p.drawPath(path)


class _Capa(QWidget):
    def __init__(self, title):
        super().__init__(flags=Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle(title)
        self.setAcceptDrops(True)

    def dragEnterEvent(self, event):
        if event.source() is None and wanted(event.mimeData()):
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
            self.came()

    def dragMoveEvent(self, event):
        event.setDropAction(Qt.DropAction.CopyAction)
        event.accept()

    def dropEvent(self, event):
        event.setDropAction(Qt.DropAction.CopyAction)    # aunque el otro ofrezca mover: aquí nada se mueve
        event.accept()
        self.owner.take(read(event.mimeData()), self.screen_name)


class Borde(_Capa):
    """La orilla. Vacía no se ve; con cosas dentro asoma una lengüeta."""

    def __init__(self, owner, screen):
        super().__init__('nimbo-bandeja')
        self.owner, self.screen_name = owner, screen.name()
        self.high = max(200, screen.geometry().height() * 2 // 5)
        self.setAccessibleName('Bandeja')
        self.fit()
        asoma.float_over(self, screen, 'nimbo-bandeja', 4)
        self.show()

    def fit(self):
        self.resize(9 if self.owner.pile.rows else 2, self.high)
        self.setToolTip(f'Bandeja: {len(self.owner.pile.rows)} dentro' if self.owner.pile.rows else '')
        self.setCursor(Qt.CursorShape.PointingHandCursor if self.owner.pile.rows else Qt.CursorShape.ArrowCursor)
        self.update()

    def came(self):
        self.owner.open(self.screen_name, True)

    def mouseReleaseEvent(self, _event):
        if self.owner.pile.rows:
            self.owner.open(self.screen_name)

    def paintEvent(self, _event):
        if not self.owner.pile.rows:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        mid, night = self.height() / 2, vitral.dark()
        p.setPen(QPen(QColor(255, 255, 255, 190), 1))
        for k, color in enumerate(('#f5b21d', '#25c0c8', '#ff8f6b')):
            y = mid - 36 + 24 * k
            p.setBrush(QColor(color).darker(115 if night else 100))
            p.drawPolygon(QPolygonF([QPointF(0, y), QPointF(8, y + 3), QPointF(8, y + 21), QPointF(0, y + 24)]))


class Cristal(_Capa):
    """Lo que sale: lo que hay dentro y con qué sacarlo."""

    def __init__(self, owner, screen):
        super().__init__('nimbo-bandeja')
        self.owner, self.screen_name, self.dragging, self.over, self.auto = owner, screen.name(), False, False, False
        self.setStyleSheet(vitral.sheet())
        self.room = screen.geometry()
        box = QVBoxLayout(self)
        box.setContentsMargins(14, 10, 12, 14)
        box.setSpacing(8)
        head = QHBoxLayout()
        head.addWidget(label('Bandeja', 'laminaTitulo'), 1)
        self.paste = button('Pegar', owner.paste, 'Meter lo último que copiaste')
        head.addWidget(self.paste)
        head.addWidget(button('✕', owner.close, 'Esconder. Lo de dentro se queda'))
        box.addLayout(head)
        self.note = label('', 'muted', True)
        box.addWidget(self.note)
        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        self.area.setFrameShape(QFrame.Shape.NoFrame)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.area.setStyleSheet('QScrollArea,QScrollArea>QWidget>QWidget{background:transparent;}')
        inside = QWidget()
        self.col = QVBoxLayout(inside)
        self.col.setContentsMargins(0, 0, 4, 0)
        self.col.setSpacing(6)
        self.area.setWidget(inside)
        box.addWidget(self.area, 1)
        self.all = Tirable(self, lambda: owner.pile.rows)
        self.all.setObjectName('card')
        self.all.setToolTip('Suéltalo en otro programa y van todas las cosas')
        line = QHBoxLayout(self.all)
        line.setContentsMargins(12, 9, 12, 9)
        self.all_text = label('Arrastra de aquí para sacarlo todo', 'tejaTexto', True)
        self.all_text.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        line.addWidget(self.all_text)
        box.addWidget(self.all)
        foot = QHBoxLayout()
        foot.setSpacing(6)
        self.copy = button('Copiar', owner.copy, 'Copiarlo todo para pegarlo en otro sitio')
        self.think = button('Preguntar ▾', self.who, 'Llevárselo a Claude, ChatGPT o la IA local. No se manda hasta que tú escribas')
        self.clear = button('Vaciar', owner.empty, 'Los archivos no se borran')
        self.undo = button('Recuperar lo de antes', owner.back)
        for b in (self.copy, self.think, self.clear, self.undo):
            foot.addWidget(b)
        foot.addStretch()
        box.addLayout(foot)
        self.going = QTimer(self, singleShot=True, interval=900)
        self.going.timeout.connect(self.leave)
        self.layer = asoma.float_over(self, screen, 'nimbo-bandeja', 4)
        asoma.margins(self.layer, left=10)
        self.fill()
        self.show()

    def who(self):
        casa.under(self.think, [(n, lambda k=k: self.owner.ask(k)) for k, n in (('claude', 'Claude'), ('gpt', 'ChatGPT'), ('local', 'IA de este PC'))])

    def tell(self, text):
        self.note.setText(text)
        self.note.setVisible(bool(text))

    def fill(self):
        while self.col.count():
            w = self.col.takeAt(0).widget()
            if w:
                w.hide()
                w.deleteLater()
        rows = self.owner.pile.rows
        for r in rows:
            self.col.addWidget(Pieza(self, r))
        self.col.addStretch()
        self.tell('' if rows else 'Suelta aquí archivos, fotos, enlaces o textos de cualquier programa. Luego los sacas todos juntos en otro.')
        for w in (self.all, self.copy, self.think, self.clear, self.area):
            w.setVisible(bool(rows))
        self.undo.setVisible(not rows and bool(self.owner.pile.old))
        self.all_text.setText(f'Arrastra de aquí para sacar {"las " + str(len(rows)) if len(rows) > 1 else "lo que hay"}')
        high = 58 * len(rows) + 150 if rows else 170
        self.resize(WIDE, min(self.room.height() * 7 // 10, high))
        self.update()

    def came(self):
        self.over = True
        self.going.stop()
        self.update()

    def dragLeaveEvent(self, _event):
        self.over = False
        self.update()
        if self.auto:
            self.going.start()

    def dropEvent(self, event):
        self.over = self.auto = False
        self.going.stop()
        super().dropEvent(event)

    def leave(self):
        """La abrió un arrastre que pasó de largo: se va sola."""
        if self.auto and not self.over and not self.underMouse():
            self.owner.close()

    def paintEvent(self, _event):
        glassy(self)
        if self.over:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(QColor('#ff8f6b'), 3))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(3, 3, -3, -3), 18, 18)


class Bandeja:
    """La lleva Ágora: una orilla por pantalla y un solo cristal."""

    def __init__(self, hub):
        self.hub, self.pile, self.edges, self.pane, self.dead = hub, Montón(), {}, None, False

    def build(self):
        """Al arrancar y cada vez que cambian las pantallas."""
        self.shut()
        if self.dead or self.hub.locked:
            return
        for screen in QApplication.screens():
            try:
                self.edges[screen.name()] = Borde(self, screen)
            except (OSError, AttributeError, RuntimeError) as error:
                self.dead = True
                print('Ágora: sin bandeja ·', str(error)[:160], flush=True)
                return

    def shut(self):
        self.close()
        for w in self.edges.values():
            if not sip.isdeleted(w):
                w.hide()
                w.deleteLater()
        self.edges = {}

    def locked(self, on):
        self.shut() if on else self.build()

    def open(self, name='', auto=False):
        if self.dead or self.hub.locked:
            return None
        screen = next((s for s in QApplication.screens() if s.name() == name), QApplication.primaryScreen())
        if self.pane is not None and self.pane.screen_name == screen.name():
            return self.pane
        self.close()
        self.pane = Cristal(self, screen)
        self.pane.auto = auto
        if auto:
            self.pane.going.start()                      # si el arrastre no llega a entrar
        return self.pane

    def close(self):
        pane, self.pane = self.pane, None
        if pane is not None and not sip.isdeleted(pane):
            pane.hide()
            pane.deleteLater()

    def toggle(self, name=''):
        return self.close() if self.pane is not None else self.open(name)

    def changed(self):
        for w in self.edges.values():
            w.fit()
        if self.pane is not None:
            QTimer.singleShot(0, lambda p=self.pane: p is self.pane and p is not None and p.fill())      # no mientras se arrastra una de sus piezas

    def take(self, rows, name='', quiet=False):
        new = self.pile.add(rows)
        self.changed()
        if not quiet:
            pane = self.open(name)
            if pane:
                pane.auto = False
                if not new:
                    QTimer.singleShot(30, lambda: pane is self.pane and pane.tell('Eso ya estaba dentro.' if rows else 'Ese programa no ha soltado nada que pueda guardar.'))
        return new

    def put(self, paths, name=''):
        return self.take([{'kind': 'archivo', 'what': p, 'name': os.path.basename(p.rstrip('/')) or p} for p in paths if os.path.isabs(p) and os.path.exists(p)], name)

    def paste(self):
        self.take(read(QApplication.clipboard().mimeData()), self.pane.screen_name if self.pane else '')

    def copy(self):
        QApplication.clipboard().setMimeData(pack(self.pile.rows))
        if self.pane:
            self.pane.tell('Copiado. Pégalo donde quieras.')

    def ask(self, who):
        import json
        files = [r['what'] for r in self.pile.rows if r['kind'] in ('archivo', 'foto')]
        words = [r['what'] for r in self.pile.rows if r['kind'] in ('texto', 'enlace')]
        self.close()
        if files:
            self.hub.bridge.Adjuntar(json.dumps(files), who)
        if words:
            self.hub.bridge.Contar('\n\n'.join(words), who)

    def drop(self, ident):
        self.pile.drop(ident)
        self.changed()

    def empty(self):
        self.pile.empty()
        self.changed()

    def back(self):
        self.pile.back()
        self.changed()
