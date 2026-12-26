#!/usr/bin/python
"""Los Contactos de Ágora: una ficha por persona con sus correos, sus citas, sus notas y sus fotos.

    contactos.py [archivo.vcf]
    contactos.py --orden '{"abre": "id"}' | '{"nueva": {"nombre": "Ana", "correos": ["ana@…"]}, "une": [clase, ref, título]}'
"""
import contextlib
import json
import sys
import urllib.parse
from datetime import date, datetime, timedelta

from PyQt6.QtCore import QBuffer, QIODevice, QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPixmap, QPolygonF
from PyQt6.QtWidgets import QApplication, QDialog, QFileDialog, QHBoxLayout, QLineEdit, QMenu, QPlainTextEdit, QSizePolicy, QSplitter, QVBoxLayout, QWidget

import casa
import contactos_motor as motor
import lazos
import vitral
from archivos_piezas import behind
from casa import ask, button, fill, label, under
from piezas_vida import Lista, Rio, Unidas, carry_rows, empty, shade
from vitral_piezas import column, readable

APP = 'org.nimbo.Contactos'


def face(row):
    pix = QPixmap()
    if row.get('cara'):
        pix.loadFromData(row['cara'])
    return pix


class Cara(QWidget):
    """Su foto o su inicial, dentro de un rosetón de su color."""

    def __init__(self):
        super().__init__()
        self.row, self.pix = {'nombre': '?'}, QPixmap()
        self.setFixedSize(116, 116)

    def put(self, row):
        self.row, self.pix = row, face(row)
        self.setAccessibleName('Foto de ' + row['nombre'])
        self.update()

    def paintEvent(self, _):
        import math
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        c, r, base = QPointF(58, 58), 56, QColor(shade(self.row['nombre']))
        p.setPen(QColor(6, 26, 36, 190) if vitral.dark() else QColor(255, 255, 255, 230))
        for k in range(12):
            a, b = k * math.tau / 12, (k + 1) * math.tau / 12
            p.setBrush(base.lighter(88 + (k * 37 + sum(map(ord, self.row['nombre']))) % 60))
            p.drawPolygon(QPolygonF([c, QPointF(c.x() + math.cos(a) * r, c.y() + math.sin(a) * r), QPointF(c.x() + math.cos(b) * r, c.y() + math.sin(b) * r)]))
        inner = QRectF(16, 16, 84, 84)
        shape = QPainterPath()
        shape.addEllipse(inner)
        p.setPen(Qt.PenStyle.NoPen)
        if self.pix.isNull():
            p.setBrush(base)
            p.drawEllipse(inner)
            f = QFont(self.font())
            f.setPixelSize(38)
            f.setWeight(QFont.Weight.Bold)
            p.setFont(f)
            p.setPen(readable(base))
            p.drawText(inner, Qt.AlignmentFlag.AlignCenter, self.row['nombre'][:1].upper())
        else:
            p.setClipPath(shape)
            side = min(self.pix.width(), self.pix.height())
            p.drawPixmap(inner, self.pix, QRectF((self.pix.width() - side) / 2, (self.pix.height() - side) / 2, side, side))


class Ficha(QDialog):
    def __init__(self, parent, row):
        super().__init__(parent)
        self.row, self.cara = row, row.get('cara')
        self.setWindowTitle('Persona')
        self.setStyleSheet(vitral.sheet() + 'QDialog{background:%s;}' % ('#143645' if vitral.dark() else '#f6faf7'))
        box = QVBoxLayout(self)
        box.setContentsMargins(20, 16, 20, 16)
        box.setSpacing(5)
        box.addWidget(label('Cambiar la ficha' if row.get('id') else 'Persona nueva', 'laminaTitulo'))
        self.fields = {}
        for key, name, hint in (('nombre', 'Nombre', ''), ('correos', 'Correos', 'Varios, separados por comas'), ('telefonos', 'Teléfonos', 'Varios, separados por comas'), ('empresa', 'Empresa', ''), ('direccion', 'Dirección', ''), ('cumple', 'Cumpleaños', '12/5/1990 o 12/5')):
            box.addWidget(label(name))
            value = row.get(key) or ''
            w = self.fields[key] = QLineEdit(', '.join(value) if isinstance(value, list) else motor.said_birth(value) if key == 'cumple' else value)
            w.setAccessibleName(name)
            w.setPlaceholderText(hint)
            box.addWidget(w)
        box.addWidget(label('Notas'))
        self.notes = QPlainTextEdit(row.get('notas') or '')
        self.notes.setAccessibleName('Notas')
        self.notes.setTabChangesFocus(True)
        self.notes.setFixedHeight(70)
        box.addWidget(self.notes)
        self.said = label('', 'muted', True)
        box.addWidget(self.said)
        line = QHBoxLayout()
        self.b_face = button('Foto…', self.pick, 'Una foto para su ficha')
        line.addWidget(self.b_face)
        line.addStretch()
        line.addWidget(button('Cancelar', self.reject))
        ok = button('Guardar', self.keep, '', 'primary')
        ok.setDefault(True)
        line.addWidget(ok)
        box.addLayout(line)
        self.setMinimumWidth(430)

    def pick(self):
        path = QFileDialog.getOpenFileName(self, 'Su foto', str(casa.special('Imágenes')), 'Imágenes (*.png *.jpg *.jpeg *.webp)')[0]
        image = QImage(path) if path else QImage()
        if image.isNull():
            return
        side = min(image.width(), image.height())
        image = image.copy((image.width() - side) // 2, (image.height() - side) // 2, side, side).scaled(320, 320, transformMode=Qt.TransformationMode.SmoothTransformation)
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        image.convertToFormat(QImage.Format.Format_RGB32).save(buffer, 'JPG', 86)
        self.cara = bytes(buffer.data())
        self.said.setText('Foto puesta. Guarda para quedártela.')

    def keep(self):
        try:
            self.ident = motor.save({**{k: w.text() for k, w in self.fields.items()}, 'id': self.row.get('id'), 'notas': self.notes.toPlainText(), 'cara': self.cara})
            self.accept()
        except ValueError as error:
            self.said.setText(str(error))


class Ventana(casa.Ventana):
    least = (360, 380)

    def __init__(self, shell):
        super().__init__(shell, 'Contactos', (980, 680))
        self.who, self.turn = None, 0
        box = QVBoxLayout(self)
        box.setContentsMargins(12, 10, 12, 12)
        top = QHBoxLayout()
        self.b_list = button('☰', lambda: self.show_side(True), 'Ver la lista')
        top.addWidget(self.b_list)
        self.search = QLineEdit()
        self.search.setPlaceholderText('Buscar a alguien')
        self.search.setAccessibleName('Buscar a alguien')
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(lambda _: (self.fill(), self.show_side(True) if self.width() < 640 and self.search.hasFocus() else None))
        top.addWidget(self.search, 1)
        self.b_bring = button('Traer', self.bring_menu, 'De tus correos o de un archivo')
        top.addWidget(self.b_bring)
        top.addWidget(button('Nueva', lambda: self.edit({}), 'Una persona nueva (Ctrl+N)', 'primary'))
        box.addLayout(top)
        split = QSplitter()
        split.setChildrenCollapsible(False)
        self.list = Lista('Personas')
        self.list.picked.connect(lambda r: self.show_one(r['ref']))
        self.list.opened.connect(lambda r: self.edit(motor.one(r['ref'])))
        self.list.asked.connect(lambda r, at: self.menu(motor.one(r['ref'])).exec(at))
        split.addWidget(self.list)
        self.scroll, col = column((14, 4, 8, 8), 10)
        self.col = col
        head = QHBoxLayout()
        self.cara = Cara()
        head.addWidget(self.cara)
        names = QVBoxLayout()
        self.name = label('', 'title', True)
        self.fact = label('', 'muted', True)
        self.fact.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        names.addStretch()
        names.addWidget(self.name)
        names.addWidget(self.fact)
        names.addStretch()
        head.addLayout(names, 1)
        col.addLayout(head)
        self.acts = QWidget()
        self.rio = Rio(self.acts)
        policy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        policy.setHeightForWidth(True)
        self.acts.setSizePolicy(policy)
        col.addWidget(self.acts)
        self.tied = Unidas(self)
        col.addWidget(self.tied)
        self.l_dates, self.dates = label('Con esta persona en la agenda', 'laminaTitulo'), Lista('Citas')
        self.l_mails, self.mails = label('Últimos correos', 'laminaTitulo'), Lista('Correos')
        for title, rows, kind in ((self.l_dates, self.dates, 'cita'), (self.l_mails, self.mails, 'correo')):
            rows.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            rows.opened.connect(lambda r, k=kind: lazos.abre(k, r['ref']))
            rows.clicked.connect(lambda at, rows=rows, k=kind: lazos.abre(k, rows.rows.items[at.row()]['ref']))
            col.addWidget(title)
            col.addWidget(rows)
        col.addStretch()
        split.addWidget(self.scroll)
        split.setSizes([310, 650])
        split.setStretchFactor(1, 1)
        box.addWidget(split, 1)
        self.keys([('Ctrl+N', lambda: self.edit({})), ('Ctrl+F', self.search.setFocus), ('Ctrl+W', self.close), ('Ctrl+Q', self.close)])
        self.fill()
        self.show_one(self.list.rows.items[0]['ref'] if self.list.rows.items else None)

    def fill(self):
        rows = motor.everyone(self.search.text())
        self.list.put([{'ref': r['id'], 'titulo': r['nombre'], 'detalle': r['empresa'] or next(iter(r['correos'] + r['telefonos']), ''), 'imagen': face(r) if r.get('cara') else None, 'derecha': '🎂' if _soon(r['cumple']) is not None and _soon(r['cumple']) < 8 else ''} for r in rows])
        self.empty_ = not rows and not self.search.text()

    def show_side(self, side):
        narrow = self.width() < 640
        self.b_list.setVisible(narrow)
        self.list.setVisible(not narrow or side)
        self.scroll.setVisible(not narrow or not side)

    def show_one(self, ident):
        self.who, self.turn = motor.one(ident) if ident else None, self.turn + 1
        r, turn = self.who, self.turn
        empty(self.rio)
        for w in (self.l_dates, self.dates, self.l_mails, self.mails):
            w.hide()
        self.cara.setVisible(bool(r))
        self.setWindowTitle((r['nombre'] + ' — ' if r else '') + 'Contactos')
        if not r:
            self.name.setText('Aún no hay nadie')
            self.fact.setText('Trae a la gente con la que te escribes, un archivo .vcf del móvil o de Google, o apunta a alguien.')
            self.rio.addWidget(button('Con quien me escribo', self.suggest, '', 'primary'))
            self.rio.addWidget(button('Un archivo .vcf…', self.load))
            return self.tied.show_of(None)
        self.cara.put(r)
        self.name.setText(r['nombre'])
        born = _soon(r['cumple'])
        self.fact.setText('\n'.join(x for x in (r['empresa'], ', '.join(r['correos']), ', '.join(r['telefonos']), r['direccion'], f"Cumple el {motor.said_birth(r['cumple'])}" + (', ¡hoy!' if born == 0 else ', mañana' if born == 1 else f', dentro de {born} días' if born < 31 else '') if r['cumple'] else '', r['notas']) if x))
        for text, fn, look in ((('Escribirle', lambda: lazos.orden('correo.py', {'escribe': {'para': r['correos'][0]}}), 'primary') if r['correos'] else (None,) * 3), ('Quedar', lambda: lazos.nueva('cita', {'frase': 'Con ' + r['nombre']}, self.thing()), ''),
                               (('Copiar el teléfono', lambda: (QApplication.clipboard().setText(r['telefonos'][0]), self.say('Copiado')), '') if r['telefonos'] else (None,) * 3), ('Cambiar', lambda: self.edit(motor.one(r['id'])), ''), ('⋯', None, '')):
            if text:
                b = button(text, fn or (lambda: None), '' if text != '⋯' else 'Más', look)
                if text == '⋯':
                    b.clicked.connect(lambda _=False, b=b: self.menu(r).exec(b.mapToGlobal(b.rect().bottomLeft())))
                self.rio.addWidget(b)
        self.acts.updateGeometry()
        self.tied.show_of(self.thing())
        behind(self, lambda: (self.dates_with(r), motor.mails_with(r['correos'], 8)), lambda v: turn == self.turn and not isinstance(v, Exception) and self.life(*v), 'contactos', 1)
        if self.width() < 640:
            self.show_side(False)
        return None

    def thing(self):
        return 'persona', self.who['id'], self.who['nombre']

    @staticmethod
    def dates_with(r):
        """Las suyas, y las que dicen su nombre."""
        import agenda_motor
        first, now, out = r['nombre'].split()[0], datetime.now(), {}
        ids = {x['ref'] for x in lazos.de('persona', r['id']) if x['clase'] == 'cita'}
        for d in agenda_motor.between(now - timedelta(days=30), now + timedelta(days=120)):
            words = (d['titulo'] + ' ' + d['notas']).replace(',', ' ').lower().split()
            if d['cal'] != 'cumple' and (d['uid'] in ids or len(first) > 2 and first.lower() in words):
                key = d['uid']
                if key not in out or out[key]['de'] < now:
                    out[key] = d
        return [{'ref': d['uid'], 'titulo': d['titulo'], 'detalle': f"{agenda_motor.said_day(d['de'])}, {agenda_motor.said_time(d)}", 'color': d['color'], 'pieza': 'agenda'} for d in sorted(out.values(), key=lambda d: d['de'], reverse=True)[:6]]

    def life(self, dates, mails):
        from buscador_motor import _day
        rows = [{'ref': m['ident'], 'titulo': m['asunto'] or '(sin asunto)', 'detalle': 'De ' + (m['nombre'] or m['de']), 'derecha': _day(m['fecha']), 'pieza': 'correo', 'color': '#25c0c8'} for m in mails]
        for title, view, some in ((self.l_dates, self.dates, dates), (self.l_mails, self.mails, rows)):
            view.put(some)
            view.setFixedHeight(len(some) * 58 + 4)
            title.setVisible(bool(some))
            view.setVisible(bool(some))

    # ----- hacer -----
    def edit(self, row, tie=None):
        box = Ficha(self, row)
        if box.exec():
            if tie:
                lazos.une(tie, ('persona', box.ident, box.fields['nombre'].text()))
            lazos.llama('persona', box.ident, motor.one(box.ident)['nombre'])
            self.search.clear()
            self.fill()
            self.list.choose(box.ident)
            self.show_one(box.ident)

    def menu(self, r):
        text = '\n'.join(x for x in (r['nombre'], r['empresa'], *r['correos'], *r['telefonos'], r['direccion']) if x)
        return fill(QMenu(self), [('Cambiar…', lambda: self.edit(r)), ('Llevar a', carry_rows(self, ('persona', r['id'], r['nombre']), '', lambda: self.show_one(r['id']))), ('Copiar la ficha', lambda: QApplication.clipboard().setText(text)), ('Guardar en un archivo .vcf…', lambda: self.export([r], r['nombre'])),
                                  *([('Cómo se llega', lambda: casa.open_path('https://www.google.com/maps/search/?api=1&query=' + urllib.parse.quote(r['direccion'])))] if r['direccion'] else []), None, ('Quitar', lambda: self.remove(r))])

    def remove(self, r):
        motor.drop(r['id'])
        self.fill()
        self.show_one(self.list.rows.items[0]['ref'] if self.list.rows.items else None)
        self.say(f"{r['nombre']}, fuera de la lista", 'Deshacer', lambda: (motor.save({**r, 'cumple': r['cumple']}), self.fill(), self.show_one(r['id'])))

    def bring_menu(self):
        under(self.b_bring, [('Con quien me escribo…', self.suggest), ('Un archivo .vcf…', self.load), ('Mis contactos de Google…', self.google), None, ('Guardarlos todos en un archivo…', lambda: self.export(motor.everyone(), 'Contactos'))])

    def google(self):
        if ask(self, 'Los de Google', 'En la página que se abre: Exportar, «vCard (para contactos de iOS)». Se descarga un archivo contacts.vcf; después, aquí, Traer → Un archivo .vcf.', (), (('no', 'Cancelar', ''), ('si', 'Abrir Google Contactos', 'primary'))) == 'si':
            casa.run(['google-chrome-stable', 'https://contacts.google.com/'])

    def load(self, path=''):
        path = path or QFileDialog.getOpenFileName(self, 'Traer contactos', str(casa.HOME), 'Contactos (*.vcf)')[0]
        if not path:
            return
        try:
            got = motor.bring(open(path, encoding='utf-8', errors='replace').read())
        except (OSError, ValueError):
            return self.say('No he podido leer ese archivo.')
        self.fill()
        self.show_one(self.list.rows.items[0]['ref'] if self.list.rows.items else None)
        self.say(f'{got[0]} personas nuevas' + (f' y {got[1]} completadas' if got[1] else '') if any(got) else 'Ahí no hay contactos.')

    def export(self, rows, name):
        path = QFileDialog.getSaveFileName(self, 'Guardar contactos', str(casa.special('Documentos') / f'{name}.vcf'), 'Contactos (*.vcf)')[0]
        if path:
            with open(path, 'w', encoding='utf-8', newline='') as f:
                f.write(motor.vcard(rows))
            self.say('Guardado')

    def suggest(self):
        self.say('Mirando tus correos…')
        behind(self, motor.suggested, self.suggested, 'contactos', 1)

    def suggested(self, rows):
        self.aviso.hide()
        if isinstance(rows, Exception) or not rows:
            return self.say('No veo a nadie nuevo en tus correos.')
        Sugeridos(self, rows).exec()
        self.fill()
        self.show_one(self.who['id'] if self.who else self.list.rows.items[0]['ref'] if self.list.rows.items else None)

    # ----- lo demás -----
    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.show_side(self.list.isVisible() and self.who is None if self.width() < 640 else True)

    def dressed(self):
        super().dressed()
        self.show_one(self.who['id'] if self.who else None)

    def hands(self):
        def step(way):
            rows = self.list.rows.items
            if rows:
                self.list.setCurrentIndex(self.list.rows.index((self.list.currentIndex().row() + way) % len(rows)))
        return {'siguiente': ('Persona siguiente', lambda: step(1)), 'anterior': ('Persona anterior', lambda: step(-1))}

    def on_view(self):
        r = self.who
        if not r:
            return {'titulo': 'Contactos', 'texto': 'Sin nadie elegido.'}
        return {'titulo': r['nombre'], 'texto': f"{r['nombre']}\n{self.fact.text()}\n\nCitas:\n" + '\n'.join(f"- {x['titulo']}: {x['detalle']}" for x in self.dates.rows.items) + '\n\nCorreos:\n' + '\n'.join(f"- {x['derecha']} {x['titulo']} ({x['detalle']})" for x in self.mails.rows.items)}


class Sugeridos(QDialog):
    """Con quien más te escribes: marcas y se apuntan."""

    def __init__(self, parent, rows):
        from PyQt6.QtWidgets import QCheckBox
        super().__init__(parent)
        self.setWindowTitle('Con quien te escribes')
        self.setStyleSheet(vitral.sheet() + 'QDialog{background:%s;}' % ('#143645' if vitral.dark() else '#f6faf7'))
        box = QVBoxLayout(self)
        box.setContentsMargins(20, 16, 20, 16)
        box.addWidget(label('Con quien más te escribes', 'laminaTitulo'))
        scroll, col = column((0, 0, 8, 0), 4)
        self.rows = []
        for r in rows:
            c = QCheckBox(f"{r['nombre']}  ·  {r['correos'][0]}")
            col.addWidget(c)
            self.rows.append((c, r))
        col.addStretch()
        box.addWidget(scroll, 1)
        line = QHBoxLayout()
        line.addStretch()
        line.addWidget(button('Cancelar', self.reject))
        line.addWidget(button('Apuntar los marcados', self.keep, '', 'primary'))
        box.addLayout(line)
        self.resize(480, 460)

    def keep(self):
        for c, r in self.rows:
            if c.isChecked():
                with contextlib.suppress(ValueError):
                    motor.save({'nombre': r['nombre'], 'correos': r['correos']})
        self.accept()


def _soon(text):
    """Días que faltan para su cumpleaños."""
    try:
        _, month, day = (text or '').rsplit('-', 2)
        today = date.today()
        for year in (today.year, today.year + 1):
            at = date(year, int(month), min(int(day), 28) if (int(month), int(day)) == (2, 29) and year % 4 else int(day))
            if at >= today:
                return (at - today).days
    except ValueError:
        return None
    return None


class Programa(casa.Programa):
    app_id, key, name = APP, 'contactos', 'Contactos'

    def open(self, what):
        w = self.windows[0] if self.windows else self.add(Ventana(self))
        w.activateWindow()
        for path in what:
            if str(path).lower().endswith('.vcf'):
                w.load(path)
        return w

    def order(self, text):
        w = self.open([])
        with contextlib.suppress(ValueError, AttributeError):
            row = json.loads(text)
            if row.get('abre'):
                who = motor.one(str(row['abre'])) or motor.by_mail(str(row['abre']))
                if who:
                    w.list.choose(who['id'])
                    w.show_one(who['id'])
                else:
                    w.say('Esa persona ya no está.')
            elif row.get('nueva') is not None:
                known = next((r for c in row['nueva'].get('correos') or [] if (r := motor.by_mail(c))), None)
                tie = tuple(row['une']) if row.get('une') else None
                if known:                                # ya la tienes: se une y se enseña
                    if tie:
                        lazos.une(tie, ('persona', known['id'], known['nombre']))
                    w.list.choose(known['id'])
                    w.show_one(known['id'])
                else:
                    QTimer.singleShot(200, lambda: w.edit({k: v for k, v in row['nueva'].items() if k in motor.FIELDS and k != 'cara'}, tie))

    def restore(self, _rows):
        self.open([])


if __name__ == '__main__':
    sys.exit(casa.start(Programa))
