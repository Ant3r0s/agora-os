"""El escritorio de Ágora: la ciudad al fondo y, encima, tus aplicaciones de verdad en marcos de vidrio.

Cada espacio enseña una aplicación o varias. Se mueven por la cabecera y se estiran por la junta:
las demás ocupan siempre el hueco que queda (mosaico.py). Ninguna tapa a otra.
"""
import math
import time
from pathlib import Path

from PyQt6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer
from PyQt6.QtGui import QColor, QPainter, QLinearGradient, QPainterPath, QPen, QPixmap, QRegion
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QMenu, QPushButton, QSizePolicy, QTabBar, QVBoxLayout, QWidget

import acople
import hueco
import mosaico
import ia_local
import vitral
from vistas import Nombres
import vitral_ciudad as ciudad
import vitral_vida as vida
from escritorio_iconos import Rejilla
from vitral_escritorio import Costura
from vitral_iconos import app_icon, main_color

HERE = Path(__file__).parent
SEAM = 12                       # hueco entre dos marcos unidos: con esto el vidrio se funde


def tint(app):
    """El color del cristal de un programa: el mismo que manda en su icono."""
    return main_color(app)


NET_TIP = 'La antena del Faro: ondas azules cuando baja, naranjas cuando sube. Tócala para ver qué lo usa.'


def speed(v):
    return f'{v / 1e6:.1f} MB/s'.replace('.', ',') if v >= 1e6 else f'{v / 1e3:.0f} kB/s'


class Mesa(QFrame):
    """La superficie del escritorio. De fondo, una vidriera quieta; con la ciudad abierta, vive y sus edificios se tocan."""

    def __init__(self, view):
        super().__init__()
        self.view, self.screen = view, view.screen
        self.setObjectName('mesa')
        self.setMouseTracking(True)
        self.press, self.minute, self.brief, self.last = None, '', ('', ''), time.monotonic()
        self.life = vida.Life(self.screen.scene())
        self.wire, self.era, self.rush = None, None, 1.0        # cable que se está tirando · hora a la que se ha vuelto · prisa
        self.beat = QTimer(self)
        self.beat.setTimerType(Qt.TimerType.PreciseTimer)
        self.beat.setInterval(vida.BEAT)
        self.beat.timeout.connect(self.live)
        self.icons = Rejilla(self)                              # tus carpetas y archivos

    # ---------- la vida ----------
    def free(self):
        return not self.view.shown()

    def town(self):
        """La ciudad está abierta y nada la tapa."""
        return self.screen.glass.town and self.free()

    def new_scene(self):
        old, links, asked, self.life = self.life, self.life.links, self.life.asked, vida.Life(self.screen.scene())
        self.life.set_links(links)
        self.life.set_cables([r[:3] for r in old.cables], old.strong)
        self.life.set_ties([r[:3] for r in old.ties], old.open_ties)
        self.life.set_bridges([(*b['key'], b['n'], *b['pieces']) for b in old.bridges])
        self.life.rate = old.rate
        self.life.sky.copy(old.sky)
        self.life.dark = old.dark
        self.light()
        self.life.set_asked(asked)
        self.update()

    def awake(self):
        """Ciudad a la vista, sin ahorro y sin ventanas de Ágora encima."""
        return self.isVisible() and self.town() and not self.screen.glass.saving and not self.screen.hub.locked

    def nudge(self):
        self.icons.sync()
        if self.awake():
            if not self.beat.isActive():
                self.last = time.monotonic()
                self.beat.start()
        else:
            self.rest()

    def rest(self):
        """Se para. Con una ventana delante no queda nadie a la vista; si solo es por ahorro, se quedan donde estaban."""
        self.beat.stop()
        if self.screen.glass.lively and not (self.town() and self.isVisible()):
            self.screen.glass.empty_street()

    def live(self):
        if not self.awake():
            return self.rest()
        glass = self.screen.glass
        if glass.cam is None:
            return None
        far = vitral.unwatched(self)                                        # en la otra pantalla, más despacio
        calm = (50 if far else 33) if glass.lively else vida.BEAT * (3 if far else 1)
        if self.beat.interval() != calm:
            self.beat.setInterval(calm)
        before = self.moving()
        now = time.monotonic()
        self.life.step(min(.25, now - self.last) * self.rush)
        self.last = now
        for box in before + self.moving():
            self.update(box)
        if glass.lively:
            glass.street(self.life)
        return None

    def moving(self):
        glass, off = self.screen.glass, self.mapTo(self.screen, QPoint(0, 0))
        rows = []
        for box in self.life.areas(not glass.lively):
            a = glass.to_screen(box.topLeft()) - QPointF(off)
            rows.append(QRectF(a.x(), a.y(), box.width() * glass.cam[2], box.height() * glass.cam[2]).toAlignedRect().adjusted(-2, -2, 2, 2))
        return rows

    def set_links(self, links):
        if links != self.life.links:
            self.life.set_links(links)
            self.update()

    def set_asked(self, rows):
        if rows[:12] != self.life.asked:
            self.life.set_asked(rows)
            self.update()

    def set_cables(self, rows, strong=False):
        if ([r[:3] for r in self.life.cables], self.life.strong) != (rows, strong):
            self.life.set_cables(rows, strong)
            self.update()

    def set_bridges(self, rows):
        if self.life:
            self.life.set_bridges(rows)

    def set_ties(self, rows, strong=False):
        if ([r[:3] for r in self.life.ties], self.life.open_ties) != (rows, strong):
            self.life.set_ties(rows, strong)
            self.update()

    # ---------- lo que flota: forasteros y sueños ----------
    def set_sky(self, rows, moon):
        sky = self.life.sky
        if rows or sky.guests:
            sky.set_guests(rows)
        if moon != sky.moon:
            sky.moon = moon
            self.update()

    def set_shop(self, shop, photo):
        sky = self.life.sky
        if shop or sky.shop:
            sky.shop, sky.shop_photo = shop, QPixmap.fromImage(photo) if photo is not None else None
            self.update()

    def on_sky(self, pos):
        """El globo o la luna que hay bajo el ratón."""
        glass = self.screen.glass
        if not self.town() or self.era is not None or glass.cam is None:
            return None
        return self.life.sky.hit((self.spot(pos) - glass.to_screen(QPointF(0, 0))) / glass.cam[2])

    def sky_tip(self, what):
        if what == 'luna':
            return 'La ciudad ha soñado algo. Tócala y decide.'
        if what == 'obrador':
            return 'Lo que está haciendo en su taller aparte. Tócalo para verlo grande o pararlo.'
        import forasteros
        row = self.life.sky.guests[what]['row']
        return f"{forasteros.title(row)}\n{row['dice']}"

    # ---------- la antena del Faro: tu internet ----------
    def net_text(self):
        down, up = self.life.rate
        return f'Tu internet: {speed(down)} ↓   {speed(up)} ↑'

    def on_net(self, pos):
        """¿El ratón está en la piedra de lo alto del Faro?"""
        if not self.town() or self.era is not None or self.screen.glass.cam is None:
            return False
        at = self.screen.glass.to_screen(self.life.lamp()) - self.spot(pos)
        return abs(at.x()) < 18 and abs(at.y()) < 18

    def set_dark(self, on):
        """Apagón: no hay cuota. Solo queda encendido el Faro."""
        if on != self.life.dark:
            self.life.dark = on
            self.light()
            self.update()

    def set_era(self, hour, rush=1.0):
        """La ciudad a otra hora; None: ahora."""
        self.era, self.rush = hour, rush
        self.light()
        self.update()

    def tick(self, data):
        """Una vez por segundo, con el estado de Ágora."""
        now = time.strftime('%H:%M')
        jobs = sum(j.get('status') in ('ejecutando', 'preparando') for j in (data.get('conversaciones') or []) + (data.get('encargos') or []))
        events = [e for e in (data.get('connections') or {}).get('calendar', []) if e.get('start', '') > time.strftime('%Y-%m-%dT%H:%M')]
        coming = f"{events[0]['start'][11:16]}  {events[0]['title'][:46]}" if events else data.get('proxima') or ''
        work = f"{jobs} {'trabajo' if jobs == 1 else 'trabajos'} en marcha" if jobs else ''
        if (now, coming, work) != (self.minute, *self.brief):
            self.minute, self.brief = now, (coming, work)
            self.update()
        self.nudge()

    def showEvent(self, event):
        super().showEvent(event)
        self.nudge()

    def hideEvent(self, event):
        super().hideEvent(event)
        self.rest()

    # ---------- el ratón ----------
    def spot(self, pos):
        return QPointF(self.mapTo(self.screen, pos))

    def mouseMoveEvent(self, event):
        glass, at = self.screen.glass, self.spot(event.position().toPoint())
        glass.light_to(at)
        if self.icons.pull(event.position().toPoint()):
            return None
        floats = self.on_sky(event.position().toPoint())
        if floats != self.life.sky.focus:
            self.life.sky.focus = floats
            self.setToolTip('')
            self.update()
        agent = glass.agent_at(at) if self.free() and not floats else None
        if self.press not in (None, ciudad.PLAZA) and event.buttons() & Qt.MouseButton.LeftButton and self.era is None:
            if self.wire is None and (at - self.press_at).manhattanLength() > 26 and agent is not self.press:
                self.setCursor(Qt.CursorShape.CrossCursor)
                self.setToolTip('')
                self.wire = at
            if self.wire is not None:                    # de un edificio a otro: un cable
                self.wire = at
                glass.set_hover(agent if agent not in (None, ciudad.PLAZA, self.press) else None)
                return self.update()
        if floats:
            glass.set_hover(None)
            self.net_hover, self.life.focus = None, None
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.setToolTip(self.sky_tip(floats))
            return None
        net = self.on_net(event.position().toPoint())
        if agent is not glass.hover or net != getattr(self, 'net_hover', False):
            glass.set_hover(agent)
            self.net_hover, self.life.focus = net, ('plaza' if agent is ciudad.PLAZA else agent['id']) if agent else None
            self.setCursor(Qt.CursorShape.PointingHandCursor if agent or net else Qt.CursorShape.ArrowCursor)
            self.setToolTip(self.net_text() + '\n' + NET_TIP if net else f"{agent['lugar']}: {agent['hace']}" + ('\n' + self.net_text() if agent['id'] == 'system' else '') + self.screen.friends(self.life.focus) if agent else '')
            self.update()
        return None

    def leaveEvent(self, _event):
        self.screen.glass.set_hover(None)
        self.life.focus, self.net_hover, self.life.sky.focus = None, False, None
        self.update()

    def mousePressEvent(self, event):
        self.press_at = self.spot(event.position().toPoint())
        self.press_sky = self.on_sky(event.position().toPoint())
        self.press = self.screen.glass.agent_at(self.press_at) if self.free() and not self.press_sky else None
        self.icons.press(event)

    def keyPressEvent(self, event):
        if not self.icons.keys(event):
            super().keyPressEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.icons.lay()

    def wheelEvent(self, event):
        event.accept() if self.icons.wheel(event) else super().wheelEvent(event)

    def dragEnterEvent(self, event):
        self.icons.drag_move(event)

    def dragMoveEvent(self, event):
        self.icons.drag_move(event)

    def dragLeaveEvent(self, _event):
        self.icons.glow(None)

    def dropEvent(self, event):
        self.icons.drop(event)

    def mouseReleaseEvent(self, event):
        agent, self.press = self.press, None
        wire, self.wire = self.wire, None
        self.icons.release()
        if not self.free():
            return
        floats = self.on_sky(event.position().toPoint())
        if floats and floats == getattr(self, 'press_sky', None) and event.button() == Qt.MouseButton.LeftButton:
            self.screen.open_compa({'luna': 'suenos', 'obrador': 'obrador'}.get(floats, 'forasteros'))
            return
        here = self.screen.glass.agent_at(self.spot(event.position().toPoint()))
        if wire is not None:
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.update()
            if here not in (None, ciudad.PLAZA, agent) and (here.get('obra') or agent.get('obra')):
                self.screen.bring(agent, here)            # un proyecto y alguien: que trabaje en su carpeta
            elif here not in (None, ciudad.PLAZA, agent):
                self.screen.new_cable(agent['id'], here['id'])
        elif self.era is not None:
            return                                        # se está mirando otro día
        elif event.button() == Qt.MouseButton.LeftButton and self.on_net(event.position().toPoint()):
            self.screen.open_compa('red')
        elif agent is here is ciudad.PLAZA:
            self.screen.open_compa('pedidos')
        elif agent and agent is here and agent.get('obra'):
            self.screen.open_compa('proyecto').show(agent['id'])
        elif agent and agent is here:
            if event.button() == Qt.MouseButton.RightButton:
                menu = QMenu(self)
                menu.addAction(f"Hablar con {agent['n']} aquí al lado", lambda: self.screen.open_compa(agent['id']))
                menu.addAction(f"Entrar en {agent['lugar']}", lambda: self.screen.enter_building(agent['id']))
                menu.exec(event.globalPosition().toPoint())
            else:                                        # al lado: la ciudad no se pierde de vista
                self.screen.open_compa(agent['id'])
        elif agent is None and here is None and event.button() == Qt.MouseButton.RightButton:
            self.screen.desk_menu(event.globalPosition().toPoint())

    def mouseDoubleClickEvent(self, event):
        if self.free() and self.screen.glass.agent_at(self.spot(event.position().toPoint())) is None and not self.screen.pedir.isVisible():
            self.screen.pedir.toggle()

    # ---------- dibujo ----------
    def paintEvent(self, event):
        if not self.town():
            if self.icons.band is not None:
                p = QPainter(self)
                p.setRenderHint(QPainter.RenderHint.Antialiasing)
                self.icons.paint(p)
            return
        glass = self.screen.glass
        if glass.cam is None:
            return
        off, night = QPointF(self.mapTo(self.screen, QPoint(0, 0))), vitral.dark()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        free = event.region().intersected(self.view.room())                # nada asoma por debajo de la terminal ni de la caja de pedir
        if self.screen.pedir.isVisible():
            free = free.subtracted(QRegion(self.screen.pedir.geometry().translated(-off.toPoint())))
        for w in (getattr(self.screen, 'viaje', None),):
            if w is not None and w.isVisible():
                free = free.subtracted(QRegion(w.geometry().translated(-off.toPoint())))
        p.setClipRegion(free)
        if self.era is not None:
            self.paint_sun(p, off)
        p.save()
        p.translate(glass.to_screen(QPointF(0, 0)) - off)
        p.scale(glass.cam[2], glass.cam[2])
        self.life.paint(p, night, not glass.lively)
        if self.wire is not None and self.press:
            self.paint_wire(p, glass)
        p.restore()
        if glass.scene == 'bahia' and self.era is None:
            self.paint_clock(p, night)
        self.paint_names(p, glass, off, night)
        if self.era is None:                              # los globos, por delante de los letreros
            p.save()
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.translate(glass.to_screen(QPointF(0, 0)) - off)
            p.scale(glass.cam[2], glass.cam[2])
            self.life.sky.paint(p, night)
            p.restore()

    def paint_wire(self, p, glass):
        a, z = vida.place(glass.scene, self.press['id']), glass.cam[2]
        b = (self.wire - glass.to_screen(QPointF(0, 0))) / z
        path = QPainterPath(a)
        path.quadTo(QPointF((a.x() + b.x()) / 2, max(a.y(), b.y()) + 40), b)
        c = QColor(self.press['col'])
        p.setBrush(Qt.BrushStyle.NoBrush)
        for wide, alpha in ((12, 70), (4, 255)):
            c.setAlpha(alpha)
            p.setPen(QPen(c, wide, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawPath(path)
        p.setPen(Qt.PenStyle.NoPen)
        self.life.glow(p, b.x(), b.y(), 26, self.press['col'], 230)

    def light(self):
        """La luz de otra hora, o la del Faro cuando no queda cuota. La pone el cristal: llega a toda la pantalla."""
        glass = self.screen.glass
        if not glass.town:
            glass.set_light(now=True)
        elif self.era is not None and glass.cam:
            from vitral_dia import sky
            at, up = self.sun()
            world = QPointF((at.x() - glass.width() / 2) / glass.cam[2] + glass.cam[0], (at.y() - glass.height() / 2) / glass.cam[2] + glass.cam[1])
            glass.set_light(sky(self.era).name(), .30 if 9 < self.era < 18 else .46, lamp=(world, 420 if up else 240, .6, (1, .84, .55) if up else (.7, .8, 1)), now=True)
        elif self.life.dark:
            s = ciudad.site(glass.scene, 'system')
            at = QPointF(s['x'], s['y'] - s['h'] * .8)
            glass.set_light('#040e18', .74, (at.x(), at.y(), 760), (at, 260, .75 if vitral.dark() else .3, (1, .86, .55)))
        else:
            glass.set_light()

    def sun(self):
        """Dónde está el sol, o la luna, a la hora que se mira. En coordenadas de la pantalla."""
        h, room = self.era, self.screen.glass
        up = 6.5 <= h <= 21
        t = (h - 6.5) / 14.5 if up else ((h - 21) % 24) / 9.5
        return QPointF(room.width() * (.04 + .92 * t), 90 + room.height() * .36 * (1 - math.sin(math.pi * t))), up

    def paint_sun(self, p, off):
        at, up = self.sun()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor('#fff6da' if up else '#eef3ff'))
        p.drawEllipse(at - off, 34 if up else 22, 34 if up else 22)

    def paint_clock(self, p, night):
        """La segunda pantalla se mira de lejos: la hora en grande y lo que viene."""
        big = min(170, self.height() * .2)
        ink = QColor('#fff7ea' if night else '#1c3f4e')
        x, y = 46, 18
        p.setPen(ink)
        p.setFont(ciudad.font(big, 200))
        p.drawText(QRectF(x, y, self.width(), big * 1.1), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, time.strftime('%H:%M'))
        days = ('lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo')
        months = ('enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre')
        t = time.localtime()
        rows = [f'{days[t.tm_wday].capitalize()}, {t.tm_mday} de {months[t.tm_mon - 1]}', *(r for r in self.brief if r)]
        at = y + big * 1.1
        for k, row in enumerate(rows):
            p.setFont(ciudad.font(26 if k == 0 else 18, 500))
            ink.setAlpha(255 if k == 0 else 215)
            p.setPen(ink)
            p.drawText(QRectF(x + 8, at, self.width() * .5, 34), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, row)
            at += 36 if k == 0 else 27

    def paint_names(self, p, glass, off, night):
        """Los nombres: discretos siempre, y con lo que están haciendo los que trabajan."""
        full = {a['id']: a['hace'] for a in ciudad.AG} if glass.wide else {}
        full.update(glass.working)
        if glass.hover:
            full[glass.hover['id']] = glass.working.get(glass.hover['id']) or glass.hover['hace']
        bay, small, bold = glass.scene == 'bahia', ciudad.font(11, 500), ciudad.font(11 if self.view.compact else 12, 600)
        rows = sorted([*ciudad.AG, *ciudad.PROJ, ciudad.PLAZA], key=lambda a: (glass.hover is a, a['id'] in full, a.get('y', 0)))
        taken = []
        for a in rows:
            s, text = ciudad.site(glass.scene, a['id']), full.get(a['id'])
            at = glass.to_screen(QPointF(s['x'], s['y'] + (-150 if a is ciudad.PLAZA and not bay else -128 if a is ciudad.PLAZA else 16 if bay else 50))) - off
            if bay and text is None and a is not ciudad.PLAZA and not a.get('obra') and ciudad._ROW.index(a['id']) % 2:
                at.setY(at.y() + 17)                      # en fila no caben todos: al tresbolillo
            p.setFont(bold)
            wide = p.fontMetrics().horizontalAdvance(a['lugar'])
            if text is None:
                box = QRectF(at.x() - wide / 2 - 7, at.y(), wide + 14, 17)
                if not p.clipRegion().intersects(box.toAlignedRect()):
                    continue
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(8, 30, 42, 120) if night else QColor(255, 255, 255, 170))
                p.drawRoundedRect(box, 8, 8)
                p.setPen(QColor('#f6f4ee' if night else '#10262d'))
                p.drawText(box, Qt.AlignmentFlag.AlignCenter, a['lugar'])
                continue
            p.setFont(small)
            text = p.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, 230)
            wide = max(wide, p.fontMetrics().horizontalAdvance(text)) + 22
            box = QRectF(min(max(4, at.x() - wide / 2), max(4, self.width() - wide - 4)), min(at.y(), self.height() - 40), wide, 36)
            while bay and any(box.adjusted(-4, 0, 4, 0).intersects(b) for b in taken):
                box.translate(0, 41)                      # juntos y con mucho que contar: uno debajo de otro
            taken.append(QRectF(box))
            if not p.clipRegion().intersects(box.toAlignedRect()):
                continue
            p.setPen(QPen(QColor(a['col']), 1.6))
            p.setBrush(QColor(8, 30, 42, 224) if night else QColor(255, 255, 255, 236))
            p.drawRoundedRect(box, 12, 12)
            p.setPen(QColor('#f6f4ee' if night else '#10262d'))
            p.setFont(bold)
            p.drawText(box.adjusted(0, 3, 0, -16), Qt.AlignmentFlag.AlignCenter, a['lugar'])
            p.setFont(small)
            p.setPen(QColor('#cfdcde' if night else '#3d565c'))
            p.drawText(box.adjusted(0, 17, 0, -2), Qt.AlignmentFlag.AlignCenter, text)


class Cabeza(QWidget):
    """Cabecera de vidrio de una aplicación real."""

    def __init__(self, view, key):
        super().__init__(view.port)
        self.view, self.key, self.start, self.moving = view, key, None, False
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setToolTip('Arrástrala para cambiar la ventana de sitio o de pantalla. Doble clic: maximizar')
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 2, 6, 0)
        row.setSpacing(3)
        self.icon, self.title = QLabel(), QLabel()
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        self.title.setObjectName('laminaTitulo')
        self.title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        row.addWidget(self.icon)
        row.addSpacing(4)
        row.addWidget(self.title, 1)
        self.join = vitral.small_button('Unir', self.join_menu, 'Poner al lado otra ventana, Claude, ChatGPT o un especialista')
        row.addWidget(self.join)
        self.ask = vitral.small_button('Pedir', self.ask_menu, 'Pedir algo sobre esta ventana a Claude, ChatGPT o la IA de este PC')
        row.addWidget(self.ask)
        self.other = vitral.small_button('⇄', lambda: view.send(key), 'Pasar a la otra pantalla')
        row.addWidget(self.other)
        row.addWidget(vitral.small_button('–', lambda: view.m.minimize(key), 'Minimizar: se queda en la barra de abajo'))
        row.addWidget(vitral.small_button('⛶', lambda: view.m.maximize(key), 'Maximizar: la barra se esconde y sale al llevar el ratón abajo'))
        row.addWidget(vitral.small_button('↗', lambda: view.m.detach(key), 'Sacar de Ágora: ventana suelta'))
        row.addWidget(vitral.small_button('✕', lambda: view.m.close(key), 'Cerrar'))
        names = Nombres(self, view.m.hub.vistas, view.screen)
        self.title.installEventFilter(names)
        for button in self.findChildren(QPushButton):
            button.setCursor(Qt.CursorShape.ArrowCursor)
            button.installEventFilter(names)

    def event(self, event):
        return True if event.type() == QEvent.Type.ToolTip else super().event(event)      # quedaría debajo de la ventana

    # ---------- moverla ----------
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.start, self.moving = event.position().toPoint(), False
        self.view.touch(self.key)

    def mouseMoveEvent(self, event):
        if self.start is None:
            return
        at = event.position().toPoint()
        if not self.moving and (at - self.start).manhattanLength() < 12:
            return
        if not self.moving:
            self.moving = True
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.view.lift(self.key)
        self.view.carry(self.key, self.mapTo(self.view.port, at))

    def mouseReleaseEvent(self, _event):
        if self.moving:
            self.view.drop(self.key)
        self.start, self.moving = None, False
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def mouseDoubleClickEvent(self, _event):
        self.start = None
        self.view.m.maximize(self.key)

    def contextMenuEvent(self, event):
        self.view.window_menu(self.key).exec(event.globalPos())

    def show_meta(self, meta):
        self.icon.setPixmap(app_icon(meta.get('app', '')).pixmap(QSize(18, 18)))
        self.title.setText(meta.get('title') or meta.get('app', 'Aplicación'))
        self.title.setToolTip(meta.get('title', ''))
        self.other.setVisible(len(self.view.m.hub.windows) > 1)

    def join_menu(self):
        menu = self.view.join_menu(self.key)
        menu.exec(self.join.mapToGlobal(QPoint(0, self.join.height())))

    def ask_menu(self):
        menu = QMenu(self)
        vitral.ask_rows(menu, self.view.screen, self.key)
        menu.exec(self.ask.mapToGlobal(QPoint(0, self.ask.height())))


class Filo(QWidget):
    """Un borde o una esquina de lo que se ve. Se arrastra para cambiar el tamaño; al acercarlo a la barra o a las esquinas, encogen."""
    LOOK = {('arriba',): Qt.CursorShape.SizeVerCursor, ('abajo',): Qt.CursorShape.SizeVerCursor, ('izquierda',): Qt.CursorShape.SizeHorCursor, ('derecha',): Qt.CursorShape.SizeHorCursor,
            ('arriba', 'izquierda'): Qt.CursorShape.SizeFDiagCursor, ('abajo', 'derecha'): Qt.CursorShape.SizeFDiagCursor, ('arriba', 'derecha'): Qt.CursorShape.SizeBDiagCursor, ('abajo', 'izquierda'): Qt.CursorShape.SizeBDiagCursor}

    lit = False                      # se está tocando a través del borde invisible de un programa

    def __init__(self, view, sides):
        super().__init__(view.port)
        self.view, self.sides, self.start, self.hot = view, sides, None, False
        self.setCursor(self.LOOK[sides])
        self.setToolTip('Arrastra para cambiar el tamaño. Doble clic: aprovechar todo el hueco')
        self.installEventFilter(Nombres(self, view.m.hub.vistas, view.screen))

    def enterEvent(self, _event):
        self.hot = True
        self.update()

    def leaveEvent(self, _event):
        self.hot = False
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.start = event.globalPosition()
            self.view.edge_take()

    def mouseMoveEvent(self, event):
        if self.start is not None:
            gone = event.globalPosition() - self.start
            self.view.edge_pull(self.sides, round(gone.x()), round(gone.y()))

    def mouseReleaseEvent(self, _event):
        if self.start is not None:
            self.start = None
            self.view.edge_drop()
        self.update()

    def mouseDoubleClickEvent(self, _event):
        self.start = None
        self.view.roomy()

    def paintEvent(self, _event):
        """Solo se ve al tocarlo: una raya de coral que se pierde en las puntas."""
        if not (self.hot or self.lit) and self.start is None:
            return
        p, w, h = QPainter(self), self.width(), self.height()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if len(self.sides) == 2:
            p.setPen(QPen(QColor('#ff8f6b'), 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            low, right = self.sides[0] == 'abajo', self.sides[1] == 'derecha'
            box = QRectF(w - 2 * w + 2 if right else 2, h - 2 * h + 2 if low else 2, 2 * w - 4, 2 * h - 4)
            return p.drawArc(box, {(True, True): 270, (True, False): 180, (False, False): 90, (False, True): 0}[low, right] * 16, 90 * 16)
        flat = self.sides[0] in ('arriba', 'abajo')
        line = QLinearGradient(0, 0, w if flat else 0, 0 if flat else h)
        for at, alpha in ((0, 0), (.2, 255), (.8, 255), (1, 0)):
            line.setColorAt(at, QColor(255, 143, 107, alpha))
        return p.fillRect(QRectF(0, h / 2 - 1, w, 2) if flat else QRectF(w / 2 - 1, 0, 2, h), line)


class Workspace(QWidget):
    def __init__(self, screen, manager):
        super().__init__()
        self.screen, self.m, self.compact = screen, manager, screen.compact
        self.edges, self.edge_from, self.edge_next = {}, None, None
        self.space, self.heads, self.held, self.seams, self.seam_at = manager.current.get(screen.output_name, 0), {}, None, {}, {}
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        self.port = Mesa(self)
        v.addWidget(self.port, 1)
        self.make_tools()
        self.update_tabs()

    # ---------- lo que va en la cabecera de la pantalla ----------
    def make_tools(self):
        self.tools = QWidget()
        r = QHBoxLayout(self.tools)
        r.setContentsMargins(0, 0, 0, 0)
        r.setSpacing(3)
        self.buttons = []
        for i in range(4):
            b = vitral.small_button(str(i + 1), lambda k=i: self.change(k), f'Espacio {i + 1}')
            b.setCheckable(True)
            b.setFixedWidth(30)
            r.addWidget(b)
            self.buttons.append(b)
        self.tabs = QTabBar()
        self.tabs.setExpanding(False)
        self.tabs.setDrawBase(False)
        self.tabs.setElideMode(Qt.TextElideMode.ElideRight)
        self.tabs.setTabsClosable(True)
        self.tabs.setUsesScrollButtons(True)
        self.tabs.setMaximumWidth(max(260, self.screen.width() - 800))
        self.tabs.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tabs.customContextMenuRequested.connect(self.tab_menu)
        self.tabs.currentChanged.connect(self.selected)
        self.tabs.tabBarClicked.connect(self.tapped)
        self.tabs.tabCloseRequested.connect(self.close_client)
        r.addWidget(self.tabs)
        r.addWidget(vitral.small_button('＋', lambda: self.screen.page('apps'), 'Abrir una aplicación'))
        more = vitral.small_button('⋯', lambda: None, 'Más opciones de este espacio')
        menu = QMenu(more)
        more.setMenu(menu)
        more.setStyleSheet('QPushButton::menu-indicator{image:none;width:0;}')
        menu.addAction('Zonas: elegir cuáles y cómo…', self.screen.open_zones)
        menu.addAction('Repartir todas las ventanas', self.spread)
        menu.addAction('Vista global de los espacios', lambda: self.screen.page('overview'))
        menu.addAction('Maximizar / restaurar', lambda: self.m.maximize(self.current_id()))
        menu.addAction('Pantalla completa / volver', lambda: self.m.fullscreen(self.current_id()))
        menu.addAction('Sacar de Ágora', lambda: self.m.detach(self.current_id()))
        menu.addAction('Recuperar vista sin cerrar', lambda: self.m.recover_surfaces(self.screen.output_name))
        menu.addAction('Actualizar ventanas', self.m.refresh)
        r.addWidget(more)

    # ---------- qué ventanas ----------
    def slot(self):
        return self.screen.output_name + '|' + str(self.space)

    def ids(self):
        return [k for k, meta in self.m.clients.items() if meta['screen'] == self.screen.output_name and meta['space'] == self.space]

    def current_id(self):
        return self.tabs.tabData(self.tabs.currentIndex()) if self.tabs.currentIndex() >= 0 else None

    def limit(self):
        return 4 if self.compact else 6

    def tree(self):
        """El reparto de este espacio, sin las ventanas que ya no están."""
        return mosaico.only(mosaico.valid(self.m.trees.get(self.slot())), set(self.awake()))

    def awake(self):
        """Las que no están minimizadas."""
        return [k for k in self.ids() if not self.m.clients[k].get('low')]

    def set_tree(self, tree):
        self.m.trees[self.slot()] = tree if isinstance(tree, dict) else None

    def shown(self):
        """Las aplicaciones que se ven ahora."""
        current = self.current_id()
        if not current or self.screen.city_mode or self.m.clients.get(current, {}).get('low'):
            return []
        rows = mosaico.leaves(self.tree())
        return rows if current in rows else [current]

    def layout_now(self):
        tree, current = self.tree(), self.current_id()
        return None if not self.shown() else tree if current in mosaico.leaves(tree) else current

    def sizes(self, keys):
        """Lo mínimo que admite cada programa, con su marco."""
        head = 27 if self.compact else 32
        return {k: (m[0] + 16, m[1] + head + 8) for k in keys if (m := self.m.clients[k].get('least') or (0, 0))}

    # ---------- la cámara de los gestos, unida a una ventana ----------
    def eye_place(self):
        """Dónde va fundida la cámara, en coordenadas de todo el escritorio. La ventana es la que elegiste o, si no está a la vista, la de delante."""
        eye = self.m.eye
        if not eye or not eye.get('on') or eye['pantalla'] != self.screen.output_name or self.screen.stack.currentWidget() is not self or self.screen.city_mode:
            return None
        frames = self.frames()
        key = eye['key'] if eye['key'] in frames else self.current_id()
        if key not in frames or self.m.clients[key].get('fullscreen'):
            return None
        if self.m.clients[key].get('maxed'):
            hole, pad = self.screen.geometry().getRect(), 8
        else:
            hole, pad = frames[key][1].translated(self.port.mapToGlobal(QPoint(0, 0))).getRect(), 0
        got = acople.nest(hole, eye['lado'], eye['a'], eye['talla'], pad)
        return {'caja': list(got[0]), 'lado': eye['lado'], 'primera': got[1], 'ultima': got[2], 'hueco': list(hole)} if got else None

    def fitted(self):
        tree = self.layout_now()
        return mosaico.suit(tree, self.room().getRect(), self.sizes(mosaico.leaves(tree)), SEAM)

    def zones(self, tree):
        """Todas esas a la vez en ese reparto, estuvieran minimizadas, maximizadas o en otro espacio."""
        keys = [k for k in mosaico.leaves(tree) if k in self.m.clients]
        tree = mosaico.only(tree, keys)
        if not keys:
            return
        for k in keys:
            meta = self.m.clients[k]
            meta.pop('low', None)
            meta['space'], meta['screen'], meta['preferred'] = self.space, self.screen.output_name, self.screen.output_name
            if meta.get('maxed'):
                self.m.maximize(k, False)
        self.set_tree(tree)
        self.m.hub.foreground = True
        self.screen.page('workspace')
        self.screen.set_city(False)
        self.show_only(keys[0])
        for w in self.m.hub.windows:
            w.fill_dock()

    def join(self, key, other, side='derecha'):
        """Pone other pegada a key; si no caben más, sale la que lleva más tiempo sin mirarse."""
        tree = self.tree()
        if key not in mosaico.leaves(tree):
            tree = key
        tree = mosaico.beside(tree, key, other, side)
        for old in mosaico.leaves(tree):
            if len(mosaico.leaves(tree)) > self.limit() and old not in (key, other):
                tree = mosaico.without(tree, old)
        self.set_tree(tree)
        self.show_only(other)

    def split(self, key):
        tree = mosaico.without(self.tree(), key)
        self.set_tree(tree)
        rows = mosaico.leaves(tree)
        self.show_only(rows[0] if rows else key)

    def spread(self):
        """Todas las de este espacio a la vista, repartidas."""
        keys = self.awake()
        now = self.current_id()
        keys = ([now] if now in keys else []) + [k for k in keys if k != now]
        if len(keys) < 2:
            return self.screen.toast('Ventanas', 'Abre al menos dos aplicaciones para repartirlas.')
        self.set_tree(mosaico.spread(keys[:self.limit()]))
        self.show_only(keys[0])

    def alone(self, key):
        """Sola en su espacio; otra vez, con las de antes."""
        rows = mosaico.leaves(self.tree())
        if len(rows) > 1:
            self.m.trees[self.slot() + '|antes'] = self.tree()
            self.set_tree(None)
        else:
            old = mosaico.only(mosaico.valid(self.m.trees.get(self.slot() + '|antes')), set(self.ids()))
            if key not in mosaico.leaves(old):
                return self.spread() if len(self.ids()) > 1 else None
            self.set_tree(old)
        return self.show_only(key)

    def touch(self, key):
        """Tocar la cabecera deja esa ventana delante, sin recolocar nada."""
        if key != self.current_id():
            self.show_only(key)

    # ---------- mover y estirar ----------
    def lift(self, key):
        self.held = self.layout_now()

    def carry(self, key, at):
        """Mientras se arrastra: el reparto se va probando en vivo y las demás se adaptan."""
        base, room = self.held, self.room()
        self.bound = self.beyond(self.port.mapToGlobal(at))
        if self.bound:                                      # va camino de la otra pantalla: aquí todo vuelve a su sitio
            if base != self.layout_now():
                self.set_tree(base)
                self.arranged()
            return
        rows = mosaico.leaves(base)
        others = [k for k in rows if k != key]
        if not others:
            mate = next((k for k in reversed(self.ids()) if k != key), None)
            u = (at.x() - room.x()) / max(1, room.width())
            v = (at.y() - room.y()) / max(1, room.height())
            if mate is None or .3 < u < .7 and v < .55:
                tree = base
            else:
                tree = mosaico.beside(mate, mate, key, mosaico.zone(room.getRect(), at.x(), at.y()) if not .34 < u < .66 else 'abajo')
        else:
            rest = mosaico.without(base, key)
            boxes = mosaico.rects(rest, room.getRect(), SEAM)
            target = min(boxes, key=lambda k: max(boxes[k][0] - at.x(), at.x() - boxes[k][0] - boxes[k][2], 0) + max(boxes[k][1] - at.y(), at.y() - boxes[k][1] - boxes[k][3], 0))
            side = mosaico.zone(boxes[target], at.x(), at.y())
            tree = mosaico.swap(base, key, target) if side == 'cambio' else mosaico.beside(rest, target, key, side)
        if tree != self.layout_now():
            self.set_tree(tree)
            self.arranged()

    def drop(self, key):
        self.held, bound, self.bound = None, self.bound, None
        if bound:
            return self.m.move(key, bound, self.m.current.get(bound, 0))
        return self.show_only(key)

    held = bound = None

    def beyond(self, point):
        """La otra pantalla, si ese punto cae en ella."""
        return next((w.output_name for w in self.m.hub.windows if w is not self.screen and w.geometry().contains(point)), None)

    def send(self, key):
        """A la siguiente pantalla, al espacio que se vea en ella."""
        names = [w.output_name for w in self.m.hub.windows]
        if len(names) < 2:
            return self.screen.toast('Ventanas', 'Solo hay una pantalla encendida.')
        there = names[(names.index(self.screen.output_name) + 1) % len(names)]
        return self.m.move(key, there, self.m.current.get(there, 0))

    def stretch(self, path, room, delta):
        tree = self.tree()
        if isinstance(tree, dict):
            self.set_tree(mosaico.stretch(tree, path, delta / max(1, room)))
            self.arranged()

    def arranged(self):
        """El vidrio va al momento; las ventanas de verdad, en cuanto el gesto da un respiro."""
        self.place_heads()
        self.screen.glass_sync()
        self.m.eye_sync(self)
        self._settle()

    def show_only(self, key):
        self.m.lift(key)
        self.m.selection[self.slot()] = key
        self.m.save()
        self.update_tabs()
        self.m.focus_target, self.m.intent_until = key, time.monotonic() + 1.2
        self.m.fit(self)

    def join_menu(self, key):
        menu, row = QMenu(self), mosaico.leaves(self.tree())
        for other in self.ids():
            if other != key and not (other in row and key in row):
                meta = self.m.clients[other]
                menu.addAction(app_icon(meta.get('app', '')), (meta['title'] or meta['app'])[:46], lambda checked=False, k=other: self.join(key, k))
        if not menu.isEmpty():
            menu.addSeparator()
        menu.addAction(ciudad.icon('claude'), 'Claude', lambda: self.screen.open_compa('claude'))
        menu.addAction(ciudad.icon('gpt'), 'ChatGPT', lambda: self.screen.open_compa('gpt'))
        if ia_local.motor.ready():
            menu.addAction(ciudad.icon('local'), 'IA local', lambda: self.screen.open_compa('local'))
        people = menu.addMenu(ciudad.icon('ciudad'), 'Un especialista')
        for a in sorted(ciudad.AG, key=lambda a: a['n']):
            people.addAction(f"{a['n']} · {a['hace']}", lambda checked=False, k=a['id']: self.screen.open_compa(k))
        if key in row and len(row) > 1:
            menu.addSeparator()
            menu.addAction('Separar', lambda: self.split(key))
        return menu

    def window_menu(self, key):
        menu = QMenu(self)
        vitral.ask_rows(menu.addMenu('Pedir a'), self.screen, key)
        menu.addAction('Minimizar', lambda: self.m.minimize(key))
        menu.addAction('Maximizar', lambda: self.m.maximize(key, True))
        menu.addAction('Pantalla completa / volver', lambda: self.m.fullscreen(key))
        size = menu.addMenu('Tamaño')
        size.addAction('Aprovechar todo el hueco, con la barra pequeña', lambda: self.roomy(True))
        size.addAction('Como siempre', lambda: self.roomy(False))
        if getattr(self.screen, 'gestures_on', False):
            eye = menu.addMenu('Cámara de los gestos')
            for side, text in (('derecha', 'Unir a la derecha'), ('izquierda', 'Unir a la izquierda'), ('arriba', 'Unir arriba'), ('abajo', 'Unir abajo')):
                eye.addAction(text, lambda checked=False, s=side: self.m.eye_join(key, s))
            if self.m.eye:
                eye.addAction('Soltarla', self.m.eye_loose)
        menu.addSeparator()
        for side in ('izquierda', 'derecha', 'arriba', 'abajo'):
            menu.addAction('Llevar ' + ('a la ' if side in ('izquierda', 'derecha') else '') + side, lambda checked=False, s=side: self.push(key, s))
        menu.addSeparator()
        menu.addAction('Zonas: varias a la vez…', self.screen.open_zones)
        menu.addAction('Repartir todas', self.spread)
        menu.addAction('Sola / con las demás', lambda: self.alone(key))
        app = self.m.clients[key].get('app', '')
        if app:
            on = self.screen.pinned(app)
            menu.addAction('Quitar de la barra' if on else 'Anclar a la barra', lambda: self.screen.pin(app, not on))
        spots = menu.addMenu('Pasar a')
        for window in self.m.hub.windows:
            if window is not self.screen:
                spots.addAction('La otra pantalla', lambda checked=False, name=window.output_name: self.m.move(key, name, self.m.current.get(name, 0)))
        for i in range(4):
            if i != self.space:
                spots.addAction(f'Espacio {i + 1}', lambda checked=False, n=i: self.m.move(key, self.screen.output_name, n))
        menu.addSeparator()
        menu.addAction('Cerrar', lambda: self.m.close(key))
        return menu

    def menu_here(self, key):
        """El mismo menú, con el teclado: junto a la cabecera de su marco."""
        frame = self.frames().get(key)
        spot = self.port.mapToGlobal(frame[0].topLeft() + QPoint(14, 36)) if frame else self.mapToGlobal(QPoint(40, 40))
        menu = self.window_menu(key)
        menu.popup(spot)
        first = next((a for a in menu.actions() if a.isEnabled() and not a.isSeparator() and not a.menu()), None)
        if first:                                        # listo para las flechas
            menu.setActiveAction(first)

    def push(self, key, side):
        """Llevarla a un borde del espacio entero."""
        rest = mosaico.without(self.tree(), key) or next((k for k in reversed(self.ids()) if k != key), None)
        if rest is None:
            return self.screen.toast('Ventanas', 'Es la única de este espacio: ya lo ocupa entero.')
        way, first = ('h' if side in ('izquierda', 'derecha') else 'v'), side in ('izquierda', 'arriba')
        self.set_tree({'d': way, 's': .5, 'a': key if first else rest, 'b': rest if first else key})
        return self.show_only(key)

    # ---------- dónde ----------
    def room(self):
        room, dock = self.port.rect(), getattr(self.screen, 'terminal_dock', None)
        if dock and dock.isVisible():
            room.setBottom(max(80, dock.mapTo(self.screen, QPoint(0, 0)).y() - self.port.mapTo(self.screen, QPoint(0, 0)).y() - SEAM))
        left, top, right, low = self.inset()
        over = left + right + 360 - room.width()
        if over > 0 and left + right:                    # en una pantalla más pequeña no cabe tanto aire
            left, right = max(0, left - over * left // (left + right)), max(0, right - over * right // (left + right))
        over = top + low + 240 - room.height()
        if over > 0 and top + low:
            top, low = max(0, top - over * top // (top + low)), max(0, low - over * low // (top + low))
        return room.adjusted(left, top, -right, -low)

    # ---------- con el teclado ----------
    def put_side(self, side):
        """Windows + flecha. Con otra ventana a la vista, se pone de ese lado; sola, ocupa esa mitad. Repetir hacia el otro lado la devuelve."""
        key = self.current_id()
        if not key or key not in self.frames():
            return
        if self.m.clients[key].get('maxed'):
            if side != 'arriba':
                self.m.maximize(key, False)
            return
        tree = self.layout_now()
        rest = mosaico.without(tree, key) if isinstance(tree, dict) else None
        if rest:
            make = mosaico.h if side in ('izquierda', 'derecha') else mosaico.v
            tree = make(.5, key, rest) if side in ('izquierda', 'arriba') else make(.5, rest, key)
            self.set_tree(tree)
            return self.show_only(key)
        now, k = self.inset(), ('derecha', 'abajo', 'izquierda', 'arriba').index(side)      # se aparta del borde contrario
        room = self.room()
        half = [0, 0, 0, 0]
        if side == 'arriba' and not any(now):
            return self.m.maximize(key, True)
        if not now[(k + 2) % 4]:                         # si estaba en la otra mitad, primero vuelve entera
            where = {'derecha': 0, 'abajo': 1, 'izquierda': 2, 'arriba': 3}[side]
            span = room.width() + now[0] + now[2] if where in (0, 2) else room.height() + now[1] + now[3]
            across = (1, 3) if where in (0, 2) else (0, 2)
            half[where] = 0 if now[where] and not any(now[n] for n in across) else span // 2 + 5
            if half[where]:
                for n in across:
                    half[n] = now[n]
        self.m.insets[self.together()] = half
        self.m.save()
        self.arranged()
        self.m.fit(self)

    # ---------- el tamaño ----------
    def together(self):
        """Las que se ven, como una clave: el tamaño que les das es suyo."""
        return '+'.join(sorted(mosaico.leaves(self.layout_now())))

    def inset(self):
        """Lo que se han apartado de cada borde: izquierda, arriba, derecha, abajo."""
        return self.m.insets.get(self.together()) or [0, 0, 0, 0]

    # ---------- tirar del borde del propio programa ----------
    def grips(self, key, x, y):
        """De qué vidrio se tira al coger ese programa por ahí: (borde de fuera o None, [juntas])."""
        found = self.frames().get(key)
        if not found:
            return None, []
        frame, hole = found
        at, room, sides = self.port.mapFromGlobal(QPoint(x, y)), self.room(), []
        l, t, r, b = at.x() - hole.left(), at.y() - hole.top(), hole.right() - at.x(), hole.bottom() - at.y()
        if min(l, t, r, b) > 14:                         # cogida por dentro, con la tecla Windows: la esquina más cercana
            sides = ['arriba' if t < b else 'abajo', 'izquierda' if l < r else 'derecha']
        else:
            sides = [s for s, d in (('abajo', b), ('izquierda', l), ('derecha', r)) if d <= 14]
        out, seams = [], []
        touch = {'arriba': frame.top() - room.top(), 'abajo': room.bottom() - frame.bottom(), 'izquierda': frame.left() - room.left(), 'derecha': room.right() - frame.right()}
        for side in sides:
            if touch[side] <= 2:
                out.append(side)
                continue
            for path, way, line, _room, a, b in mosaico.seams(self.fitted(), room.getRect(), SEAM):
                line = QRect(*line)
                gap = {'derecha': line.left() - frame.right(), 'izquierda': frame.left() - line.right(), 'abajo': line.top() - frame.bottom(), 'arriba': frame.top() - line.bottom()}[side]
                if way == ('h' if side in ('izquierda', 'derecha') else 'v') and key in (a if side in ('derecha', 'abajo') else b) and abs(gap) <= SEAM:
                    seams.append(path + way)
                    break
        out = tuple(out)
        if out not in self.edges:                        # con la terminal abajo, ese borde no se mueve
            out = next(((s,) for s in out if (s,) in self.edges), None)
        return out or None, [k for k in seams if k in self.seams]

    def graze(self, key=None, x=0, y=0):
        """El ratón está sobre el borde invisible de un programa: se enciende el de vidrio."""
        out, seams = self.grips(key, x, y) if key else (None, [])
        for own, piece in [(k == out, e) for k, e in self.edges.items()] + [(k in seams, e) for k, e in self.seams.items()]:
            if piece.lit != own:
                piece.lit = own
                piece.update()

    def pull_take(self, key, x, y):
        out, seams = self.grips(key, x, y)
        if not out and not seams:
            return False
        self.graze(key, x, y)
        self.pulled = out, seams, (x, y), [x, y]
        if out:
            self.edge_take()
        return True

    def pull(self, x, y):
        out, seams, start, last = self.pulled
        if out:
            self.edge_pull(out, x - start[0], y - start[1])
        for key in seams:
            n = 0 if key[-1] == 'h' else 1
            if key in self.seam_at and (x, y)[n] != last[n]:
                self.stretch(*self.seam_at[key], (x, y)[n] - last[n])
        last[:] = x, y

    def pull_drop(self):
        if self.pulled[0]:
            self.edge_drop()
        else:
            self.m.fit(self)
        self.pulled = None
        self.graze()

    def place_of(self, key):
        """Su hueco ahora mismo, aunque el gesto siga."""
        found = self.frames().get(key)
        if not found:
            return None
        at = self.port.mapToGlobal(found[1].topLeft())
        return [at.x(), at.y(), max(50, found[1].width()), max(50, found[1].height())]

    def edge_take(self):
        self.edge_from = self.together(), list(self.inset()), hueco.of(self.screen.output_name), self.room(), mosaico.least(self.layout_now(), self.sizes(mosaico.leaves(self.layout_now())), SEAM)

    def edge_pull(self, sides, dx, dy):
        """Hacia fuera, primero vuelve a su sitio y luego la barra o las esquinas ceden; hacia dentro, se hace pequeña."""
        if self.edge_from is None or self.edge_from[0] != self.together():
            return
        _key, was, near, room, least = self.edge_from
        inset, near, spans = list(was), list(near), hueco.spans(self.compact)
        wide, high = room.width() - max(360, least[0]), room.height() - max(240, least[1])      # lo que aún puede encoger
        for side in sides:
            k = ('izquierda', 'arriba', 'derecha', 'abajo').index(side)
            if side in ('izquierda', 'derecha'):
                gone = max(-wide, -dx if side == 'izquierda' else dx)
                inset[k] = hueco.split(min(0, gone - was[k]), 1)[1]
            else:
                n = 0 if side == 'arriba' else 1
                gone = max(-high, -dy if side == 'arriba' else dy)
                near[n], inset[k] = hueco.split(near[n] * spans[n] - was[k] + gone, spans[n])
        self.edge_next = inset, near
        if not hasattr(self, 'edge_beat'):
            self.edge_beat = QTimer(self)
            self.edge_beat.setSingleShot(True)
            self.edge_beat.setInterval(16)
            self.edge_beat.timeout.connect(self.edge_step)
        if not self.edge_beat.isActive():
            self.edge_beat.start()

    def edge_step(self):
        if self.edge_next is None:
            return
        (inset, near), self.edge_next = self.edge_next, None
        self.set_size(inset, near)
        self.arranged()

    def set_size(self, inset, near):
        self.m.insets[self.together()] = inset
        hueco.hold(self.screen.output_name, *near)
        self.screen.snug()

    def edge_drop(self):
        self.edge_step()
        self.edge_from = None
        hueco.save()
        self.m.fit(self)                                 # la última posición, y guardada
        self.m.save()
        self.m.hub.share_city()                          # los habitantes se posan en la barra: que sepan dónde está

    def roomy(self, on=None):
        """Todo el hueco para las ventanas, sin tapar la barra; otra vez, como siempre."""
        full = not any(self.inset()) and hueco.of(self.screen.output_name) == (1.0, 1.0)
        on = not full if on is None else on
        self.set_size([0, 0, 0, 0], (1.0, 1.0) if on else (0.0, 0.0))
        self.arranged()
        self.edge_drop()

    def place_edges(self):
        """Los bordes que se pueden coger, por fuera de todo lo que se ve."""
        frames = self.frames()
        dock = getattr(self.screen, 'terminal_dock', None)
        rows, fixed = {}, dock is not None and dock.isVisible()      # con la terminal abajo, ese borde es suyo
        if frames:
            r = self.room()
            x, y, w, h = r.getRect()
            a, b, c, d = (min(7, n) for n in (x, y, self.port.width() - x - w, self.port.height() - y - h))      # con aire alrededor, más fáciles de coger
            rows = {('arriba',): (x + 14, y - b, w - 28, 5 + b), ('izquierda',): (x - a, y + 14, 7 + a, h - 28), ('derecha',): (x + w - 7, y + 14, 7 + c, h - 28), ('arriba', 'izquierda'): (x - a, y - b, 11 + a, 11 + b), ('arriba', 'derecha'): (x + w - 11, y - b, 11 + c, 11 + b)}
            if not fixed:
                rows |= {('abajo',): (x + 14, y + h - 7, w - 28, 7 + d), ('abajo', 'izquierda'): (x - a, y + h - 14, 14 + a, 14 + d), ('abajo', 'derecha'): (x + w - 14, y + h - 14, 14 + c, 14 + d)}
        for sides in [s for s in self.edges if s not in rows]:
            self.edges.pop(sides).deleteLater()
        for sides, box in rows.items():
            edge = self.edges.get(sides)
            if edge is None:
                edge = self.edges[sides] = Filo(self, sides)
                edge.show()
            edge.setGeometry(*box)
            edge.raise_()

    def frames(self):
        """{clave: (marco de vidrio, hueco de la ventana)} en coordenadas de port."""
        head = 27 if self.compact else 32
        boxes = mosaico.rects(self.fitted(), self.room().getRect(), SEAM)
        return {key: (QRect(*box), QRect(*box).adjusted(8, head, -8, -8)) for key, box in boxes.items()}

    def pairs(self):
        """Las uniones entre dos ventanas sueltas: ahí cuelga una gota."""
        return [(way, QRect(*line), a[0], b[0]) for _path, way, line, _room, a, b in mosaico.seams(self.fitted(), self.room().getRect(), SEAM) if len(a) == len(b) == 1]

    def _settle(self):
        if not hasattr(self, 'settle'):
            self.settle = QTimer(self)
            self.settle.setSingleShot(True)
            self.settle.setInterval(90)
            self.settle.timeout.connect(lambda: self.m.fit(self))
        if not self.settle.isActive():                   # a tirones regulares, no solo al final
            self.settle.start()

    def place_heads(self):
        frames, high = self.frames(), 27 if self.compact else 32
        for key in [k for k in self.heads if k not in frames]:
            self.heads.pop(key).deleteLater()
        for key, (frame, _hole) in frames.items():
            head = self.heads.get(key)
            if head is None:
                head = self.heads[key] = Cabeza(self, key)
            head.show_meta(self.m.clients[key])
            head.setGeometry(frame.x(), frame.y() + 1, frame.width(), high - 2)
            head.show()
        self.place_seams()
        self.place_edges()
        self.port.update()
        self.port.nudge()

    def place_seams(self):
        rows = {path + way: (path, way, line, room) for path, way, line, room, _a, _b in mosaico.seams(self.fitted(), self.room().getRect(), SEAM)}
        for key in [k for k in self.seams if k not in rows]:
            self.seams.pop(key).deleteLater()
        for key, (path, way, line, room) in rows.items():
            seam = self.seams.get(key)
            if seam is None:
                seam = self.seams[key] = Costura(self.port, way)
                seam.pulled.connect(lambda delta, k=key: self.stretch(*self.seam_at[k], delta))
                seam.done.connect(lambda: self.m.fit(self))
                seam.show()
            seam.setGeometry(*line)
        self.seam_at = {key: (path, room) for key, (path, _w, _l, room) in rows.items()}

    # ---------- pestañas ----------
    def update_tabs(self):
        current = self.m.selection.get(self.slot(), self.current_id())
        self.tabs.blockSignals(True)
        while self.tabs.count():
            self.tabs.removeTab(0)
        for key in self.ids():
            meta = self.m.clients[key]
            title = meta['title'] or meta.get('app', 'Aplicación')
            idx = self.tabs.addTab(app_icon(meta.get('app', '')), title[:20 if self.compact else 28])
            self.tabs.setTabData(idx, key)
            self.tabs.setTabToolTip(idx, meta['title'] + (' (minimizada)' if meta.get('low') else ''))
            if meta.get('low'):
                self.tabs.setTabTextColor(idx, QColor(246, 244, 238, 130) if vitral.dark() else QColor(16, 38, 45, 130))
            if key == current:
                self.tabs.setCurrentIndex(idx)
        for i, b in enumerate(self.buttons):
            count = sum(1 for m in self.m.clients.values() if m['screen'] == self.screen.output_name and m['space'] == i)
            b.setChecked(i == self.space)
            b.setText(str(i + 1) + ('•' if count else ''))
            b.setToolTip(f'Espacio {i + 1}: ' + (f'{count} abiertas' if count > 1 else 'una abierta' if count else 'libre'))
        self.tabs.blockSignals(False)
        self.tabs.setVisible(self.tabs.count() > 1)
        self.place_heads()
        self.screen.glass_sync()

    def change(self, space):
        if self.current_id():
            self.m.selection[self.slot()] = self.current_id()
        self.screen.set_city(False)
        self.space = space
        self.m.current[self.screen.output_name] = space
        self.m.save()
        self.update_tabs()
        self.m.focus_target, self.m.intent_until = self.current_id(), time.monotonic() + 1.2
        self.m.fit(self)

    def step(self, way):
        """Windows + Ctrl + flecha: al espacio de al lado."""
        self.change((self.space + way) % len(self.buttons))

    def tapped(self, index):
        """Tocar la pestaña de una minimizada la devuelve, aunque ya fuera la elegida."""
        key = self.tabs.tabData(index) if index >= 0 else None
        if key and key == self.current_id() and self.m.clients.get(key, {}).get('low'):
            self.screen.set_city(False)
            self.show_only(key)

    def selected(self, *_):
        if self.current_id():
            self.screen.set_city(False)
            self.show_only(self.current_id())

    def tab_menu(self, pos):
        index = self.tabs.tabAt(pos)
        if index < 0:
            return
        key = self.tabs.tabData(index)
        menu = QMenu(self)
        low = self.m.clients[key].get('low')
        menu.addAction('Volver a enseñarla' if low else 'Minimizar', lambda: self.show_only(key) if low else self.m.minimize(key))
        menu.addAction('Maximizar / restaurar', lambda: self.m.maximize(key))
        menu.addAction('Pantalla completa / volver', lambda: self.m.fullscreen(key))
        if key != self.current_id():
            menu.addAction('Poner al lado de la de delante', lambda: self.join(self.current_id(), key))
            menu.addAction('Poner debajo de la de delante', lambda: self.join(self.current_id(), key, 'abajo'))
        move = menu.addMenu('Mover a espacio')
        for i in range(4):
            move.addAction('Espacio ' + str(i + 1), lambda _=False, n=i: self.m.move(key, self.screen.output_name, n))
        monitors = menu.addMenu('Mover a pantalla')
        for window in self.m.hub.windows:
            monitors.addAction(window.output_name, lambda _=False, name=window.output_name: self.m.move(key, name, self.m.current.get(name, 0)))
        menu.addSeparator()
        menu.addAction('Sacar de Ágora', lambda: self.m.detach(key))
        menu.addAction('Cerrar ventana', lambda: self.m.close(key))
        menu.exec(self.tabs.mapToGlobal(pos))

    def close_client(self, index):
        key = self.tabs.tabData(index)
        if key:
            self.m.close(key)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.place_heads()
        self.screen.glass_sync()
        QTimer.singleShot(70, lambda: self.m.fit(self))
