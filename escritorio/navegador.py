#!/usr/bin/python
"""Navegador: Chromium por dentro, vidrio por fuera.

    navegador.py [dirección…]        abre una pestaña por dirección
    navegador.py --privada           una ventana que no recuerda nada
    navegador.py --web=org.nimbo…    una web que es una aplicación
    navegador.py --vigila            mira las webs que vigilas y se va

El motor es QtWebEngine (Chromium con los parches de seguridad de Qt). Las pestañas que no miras se duermen.
"""
import contextlib
import json
import os
import re
import sys
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path.home() / '.local/share/taller')]
from PyQt6 import sip  # noqa: E402
from PyQt6.QtCore import QEvent, QEventLoop, QMetaType, QObject, QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, QUrl, QUrlQuery, pyqtClassInfo, pyqtSignal, pyqtSlot  # noqa: E402
from PyQt6.QtDBus import QDBusArgument, QDBusConnection, QDBusInterface  # noqa: E402
from PyQt6.QtGui import QAction, QColor, QFont, QIcon, QKeySequence, QPainter, QPen, QPolygonF  # noqa: E402
from PyQt6.QtWebEngineCore import (QWebEngineDownloadRequest, QWebEngineNewWindowRequest, QWebEnginePage, QWebEnginePermission, QWebEngineProfile, QWebEngineSettings, QWebEngineUrlRequestInfo,  # noqa: E402
                                   QWebEngineUrlRequestInterceptor)
from PyQt6.QtWebEngineWidgets import QWebEngineView  # noqa: E402
from PyQt6.QtWidgets import QApplication, QFrame, QGridLayout, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QMenu, QProgressBar, QPushButton, QSplitter, QTextBrowser, QVBoxLayout, QWidget  # noqa: E402

import navegador_escudo as escudo  # noqa: E402
import navegador_extra as extra  # noqa: E402
import navegador_motor as motor  # noqa: E402
import navegador_vigila as vigila  # noqa: E402
import vitral  # noqa: E402
import vitral_ciudad as ciudad  # noqa: E402
import vitral_tono  # noqa: E402
from archivos import button, hub_call, label  # noqa: E402
from vitral_piezas import ink, plate, readable  # noqa: E402

HOME, APP = Path.home(), 'org.nimbo.Navegador'
TINTS = ('#5a8df0', '#1fbf83', '#ff8f6b', '#9b6be0', '#f5b21d', '#25c0c8', '#ee4f9b')
P = QWebEnginePermission.PermissionType
ASKS = {P.MediaAudioCapture: 'usar tu micrófono', P.MediaVideoCapture: 'usar tu cámara', P.MediaAudioVideoCapture: 'usar tu cámara y tu micrófono', P.Geolocation: 'saber dónde estás', P.Notifications: 'mandarte avisos', P.ClipboardReadWrite: 'leer lo que has copiado',
        P.DesktopVideoCapture: 'ver tu pantalla', P.DesktopAudioVideoCapture: 'ver y oír tu pantalla', P.MouseLock: 'quedarse con el ratón', P.LocalFontsAccess: 'ver qué letras tienes instaladas'}


def tint(name):
    return TINTS[sum(map(ord, name)) % len(TINTS)] if name else '#5a8df0'


def vitral_colors():
    from carpetas_color import PALETTE, USUAL
    return [(name.split(',')[0], c or USUAL) for name, c in PALETTE]


def vitral_dot(color):
    """Una pieza de vidrio de ese color, para los menús."""
    from PyQt6.QtGui import QPixmap
    pm = QPixmap(32, 32)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor(6, 26, 36, 170), 1.6))
    for cut, light in ((((16, 3), (29, 16), (16, 16)), 130), (((29, 16), (16, 29), (16, 16)), 100), (((16, 29), (3, 16), (16, 16)), 86), (((3, 16), (16, 3), (16, 16)), 114)):
        p.setBrush(QColor(color).lighter(light))
        p.drawPolygon(QPolygonF([QPointF(*c) for c in cut]))
    p.end()
    return QIcon(pm)


def spoken(url):
    """Lo que se enseña de una dirección: a quién perteneces, sin el resto."""
    u = QUrl(url)
    return u.toDisplayString(QUrl.UrlFormattingOption.RemoveUserInfo) if u.scheme() not in ('http', 'https') else u.host() + (f':{u.port()}' if u.port() > 0 else '')


# ---------- escudo ----------
R = QWebEngineUrlRequestInfo.ResourceType


class Escudo(QWebEngineUrlRequestInterceptor):
    caught = pyqtSignal(str)
    kinds = {R.ResourceTypeSubFrame: 'frame', R.ResourceTypeStylesheet: 'stylesheet', R.ResourceTypeScript: 'script', R.ResourceTypeImage: 'image', R.ResourceTypeFavicon: 'image', R.ResourceTypeFontResource: 'font', R.ResourceTypeObject: 'object', R.ResourceTypeMedia: 'media',
             R.ResourceTypeXhr: 'xhr', R.ResourceTypePing: 'ping', R.ResourceTypeWebSocket: 'websocket'}

    def guards(self, url):
        return self.on and motor.host(url) not in self.free and motor._top(motor.host(url)) not in self.pause

    def __init__(self, parent):
        super().__init__(parent)
        self.on, self.free, self.pause = motor.settings()['escudo'], set(), set()     # pause: hasta que se cierre el navegador

    def interceptRequest(self, info):
        first = info.firstPartyUrl().host()
        if not self.on or info.resourceType() == QWebEngineUrlRequestInfo.ResourceType.ResourceTypeMainFrame or first.removeprefix('www.') in self.free:
            return
        host, mine = info.requestUrl().host(), motor._top(first)
        if mine in escudo.FREE or motor._top(info.initiator().host()) in escudo.FREE:
            return                                       # YouTube: sus anuncios se silencian, no se cortan
        if motor.blocked(host, first) or escudo.rules.count and info.requestUrl().scheme() in ('http', 'https', 'ws', 'wss') and escudo.rules.blocks(info.requestUrl().toString(), host, first, motor._top(host) != mine, self.kinds.get(info.resourceType(), 'other')):
            info.block(True)
            self.caught.emit(first)


# ---------- la página ----------
class Pagina(QWebEnginePage):
    def __init__(self, profile, tab):
        super().__init__(profile, tab.window_)
        self.tab = tab
        self.certificateError.connect(self.bad_certificate)

    def bad_certificate(self, error):
        error.rejectCertificate()                        # nunca se pasa por encima: se dice y ya está
        if error.isMainFrame():
            self.tab.window_.ask_bar(f'{spoken(error.url())} no demuestra ser quien dice. No la he abierto.', ())

    def javaScriptConsoleMessage(self, _level, text, _line, _source):
        if text.startswith('agora-video-falla ') and motor._top(motor.host(self.url().toString())) in escudo.FREE:
            self.tab.video_failed(text[18:900])
        elif text == 'agora-video-va':
            self.tab.video_fine()


class Hoja(QWebEngineView):
    """La vista de una pestaña, con el menú de Ágora."""

    def __init__(self, tab):
        super().__init__(tab.window_)
        self.tab = tab

    def contextMenuEvent(self, event):
        data, w, page = self.lastContextMenuRequest(), self.tab.window_, self.page()
        if data is None:
            return
        menu, A = QMenu(self), QWebEnginePage.WebAction

        def web(action, text):
            page.action(action).setText(text)
            menu.addAction(page.action(action))
        link, chosen = data.linkUrl(), data.selectedText().strip()
        if data.misspelledWord():
            for word in data.spellCheckerSuggestions()[:5]:
                menu.addAction(word, lambda x=word: page.replaceMisspelledWord(x))
            menu.addSeparator()
        if link.isValid() and not link.isEmpty():
            menu.addAction('Abrir en otra pestaña', lambda: w.new_tab(link.toString(), False))
            menu.addAction('Abrir al lado', lambda: w.beside(link.toString()))
            if not w.private:
                menu.addAction('Abrir en ventana privada', lambda: w.shell.open([link.toString()], True))
            web(A.CopyLinkToClipboard, 'Copiar la dirección')
            web(A.DownloadLinkToDisk, 'Guardar en Descargas')
            menu.addSeparator()
        if data.mediaType() == data.MediaType.MediaTypeImage:
            web(A.CopyImageToClipboard, 'Copiar la imagen')
            web(A.DownloadImageToDisk, 'Guardar la imagen')
            menu.addSeparator()
        if data.mediaType() == data.MediaType.MediaTypeVideo:
            menu.addAction('Vídeo flotante', lambda: extra.float_video(w, self.tab))
            menu.addSeparator()
        if data.isContentEditable():
            web(A.Undo, 'Deshacer')
            web(A.Cut, 'Cortar')
            web(A.Copy, 'Copiar')
            web(A.Paste, 'Pegar')
            web(A.SelectAll, 'Seleccionar todo')
        elif chosen:
            web(A.Copy, 'Copiar')
            menu.addAction('Buscar «' + chosen[:26] + ('…' if len(chosen) > 26 else '') + '»', lambda: w.new_tab(motor.SEARCH[motor.settings()['buscador']][1] + bytes(QUrl.toPercentEncoding(chosen[:300])).decode()))
            menu.addAction('Preguntar a la ciudad', lambda: w.to_city(chosen))
        else:
            for text, fn in (('Atrás', w.back), ('Adelante', w.forth), ('Volver a cargar', w.reload), ('Leer sin ruido', w.read), ('Guardar en PDF', w.pdf), ('Preguntar a la ciudad por esta página', w.ask_city)):
                menu.addAction(text, fn)
        menu.addSeparator()
        web(A.InspectElement, 'Ver por dentro')
        page.action(A.InspectElement).triggered.connect(w.inside, Qt.ConnectionType.UniqueConnection) if not getattr(self, 'linked', False) else None
        self.linked = True
        menu.exec(event.globalPos())


# ---------- una pestaña ----------
class Pestana(QObject):
    def __init__(self, window, url='', title=''):
        super().__init__(window)
        self.window_, self.url, self.title, self.icon, self.view, self.load, self.caught = window, url, title, QIcon(), None, 100, 0
        self.color, self.last, self.read, self.bad = tint(motor.host(url)), time.monotonic(), None, ''
        self.tries = []                                  # cuándo ha fallado aquí un vídeo
        self.group, self.fixed, self.floating, self.failed = '', False, None, False

    def wake(self):
        """La página se crea la primera vez que la miras: las que vuelven de ayer no ocupan nada."""
        if self.view is None and self.url:
            self.make()
            self.view.setUrl(QUrl(self.url))
        elif self.view and self.view.page().lifecycleState() != QWebEnginePage.LifecycleState.Active:
            self.view.page().setLifecycleState(QWebEnginePage.LifecycleState.Active)
        self.last = time.monotonic()
        return self.view

    def make(self):
        w = self.window_
        self.view = Hoja(self)
        page = Pagina(w.profile, self)
        page.setParent(self.view)
        self.view.setPage(page)
        page.setBackgroundColor(QColor('#ffffff'))
        page.urlChanged.connect(self.moved)
        page.titleChanged.connect(self.named)
        page.iconChanged.connect(self.drawn)
        page.loadStarted.connect(lambda: self.going(1))
        page.loadProgress.connect(self.going)
        page.loadFinished.connect(self.arrived)
        page.recentlyAudibleChanged.connect(lambda _: w.told(self))
        page.newWindowRequested.connect(self.sprout)
        page.fullScreenRequested.connect(lambda r: (r.accept(), w.whole(r.toggleOn(), self)))
        page.permissionRequested.connect(self.wants)
        page.desktopMediaRequested.connect(self.wants_screen)
        page.windowCloseRequested.connect(lambda: w.close_tab(self))
        page.renderProcessTerminated.connect(self.fell)
        page.authenticationRequired.connect(self.login)
        page.printRequested.connect(w.pdf)
        page.linkHovered.connect(w.hover)
        w.pile.addWidget(self.view)
        self.view.hide()

    def going(self, n):
        self.load = n
        if n == 1:
            self.caught, self.bad = 0, ''
            self.window_.shell.lights.pop(self, None)
        self.window_.told(self)

    def moved(self, url):
        text = url.toString()
        if text in ('', 'about:blank') and self.url:
            return
        if motor.host(text) != motor.host(self.url):
            self.icon = QIcon()
            self.window_.sort_soon()
        self.url, self.color = text, tint(motor.host(text))
        self.view.setZoomFactor(motor.site(motor.host(text))[0])
        self.shut_reader()
        self.window_.told(self)
        if url.host() == 'accounts.google.com' and '/signin/rejected' in url.path():
            self.no_google(url)

    def no_google(self, url):
        """Google decide en qué programas deja identificarse. No se disfraza nada: se dice y se ofrece Chrome."""
        back = QUrl(QUrlQuery(url).queryItemValue('continue', QUrl.ComponentFormattingOption.FullyDecoded))
        good = back.scheme() == 'https' and motor._top(back.host()) in ('google.com', 'youtube.com')
        where = back.toString(QUrl.ComponentFormattingOption.FullyEncoded) if good else 'https://accounts.google.com/'
        self.window_.ask_bar('Google no deja iniciar sesión en este navegador. En Chrome sí puedes.', (('Seguir en Chrome', lambda: self.window_.chrome_at(where)),), self)

    def named(self, title):
        self.title = title
        if self.window_.web:
            self.tally()
        if not self.window_.private:
            motor.titled(self.url, title)
        self.window_.told(self)

    def tally(self):
        """«(3) WhatsApp»: si sube la cuenta es que ha llegado algo, aunque no le hayas dejado mandar avisos."""
        found = re.match(r'\((\d{1,4})\+?\)', self.title or '')
        many, before = int(found[1]) if found else 0, getattr(self, 'many', 0)
        if many > before:
            hub_call('Llega', self.window_.web['id'])
        if many:
            self.many = many
        elif before:                                     # hay webs que alternan el título: a cero solo si se queda así
            QTimer.singleShot(4000, lambda: setattr(self, 'many', 0) if not re.match(r'\(\d', self.title or '') else None)

    def drawn(self, icon):
        self.icon = icon
        image = icon.pixmap(16, 16).toImage()
        best, most = None, 0
        for x in range(0, image.width(), 2):
            for y in range(0, image.height(), 2):
                c = image.pixelColor(x, y)
                if c.alpha() > 200 and c.saturation() * c.value() > most:
                    best, most = c, c.saturation() * c.value()
        if best is not None and most > 9000:
            self.color = best.name()
        self.window_.told(self)

    def arrived(self, ok):
        self.load = 100
        if ok and not self.window_.private:
            motor.visit(self.url, self.title)
        if ok and self.view and self.url.startswith(('http://', 'https://')):
            self.clean()
        self.window_.told(self)

    def clean(self):
        """Esconde los huecos de los anuncios y, en YouTube, los silencia."""
        page, name, guards = self.view.page(), QUrl(self.url).host(), self.window_.shell.shield.guards(self.url)
        if motor._top(name) in escudo.FREE:
            page.runJavaScript(escudo.TUBE.replace('SALTAR', 'true' if guards else 'false'), 1)
        elif guards and escudo.rules.count:
            css = escudo.rules.css(name)
            if css:
                page.runJavaScript(escudo.style(css, 'suyo'), 1)

            def got(names):
                found = escudo.rules.css_for(name, names) if isinstance(names, list) else []
                if found and not sip.isdeleted(page):
                    page.runJavaScript(escudo.style(found, 'todos'), 1)
            for wait in (0, 2500):                       # algunos llegan tarde
                QTimer.singleShot(wait, lambda: sip.isdeleted(page) or page.runJavaScript(escudo.NAMES, 1, got))

    def video_failed(self, why):
        """Lo intenta otra vez solo: primero sin el Escudo, que es lo que YouTube suele no perdonar, y luego tal cual. Si no, ofrece salidas."""
        page, name, w = self.view.page(), motor.host(self.url), self.window_
        guards, now = w.shell.shield.guards(self.url), time.monotonic()
        if self.tries and now - self.tries[-1] > 600:
            self.tries = []
        self.tries.append(now)
        step = len(self.tries)

        def noted(more):
            with contextlib.suppress(ValueError, TypeError):
                self.note_video({'escudo': guards, 'listas': escudo.rules.count, 'intento': step, **json.loads(why), **json.loads(more or '{}')})
            if sip.isdeleted(self) or not self.view:
                return
            if step == 1 and guards:
                w.shell.shield.pause.add(motor._top(name))
            w.quiet('YouTube ')
            if step <= 2:
                w.ask_bar('YouTube ha fallado. Lo intento otra vez' + (' sin el Escudo, hasta que cierres el navegador.' if step == 1 and guards else '.'), ())
                QTimer.singleShot(600 if step == 1 else 2500, lambda: sip.isdeleted(self) or self.view and self.view.reload())
            else:
                w.ask_bar('YouTube sigue sin poner este vídeo. No es tu conexión: se lo niega a este navegador.', (('Abrir en Chrome', lambda: w.in_chrome(self)), ('Volver a cargar', lambda: self.view and self.view.reload())), self)
        page.runJavaScript(escudo.WHY, 0, noted)

    def video_fine(self):
        if self.tries and self.tries[-1] > 0:
            self.note_video({'recuperado': True, 'intento': len(self.tries), 'escudo': self.window_.shell.shield.guards(self.url)})
            self.tries = []
            self.window_.quiet('YouTube ')

    @staticmethod
    def note_video(row):
        """Para poder saber por qué, la próxima vez. Sin la dirección del vídeo."""
        with contextlib.suppress(OSError, ValueError):
            path = motor.STORE / 'fallos.jsonl'
            rows = path.read_text().splitlines()[-49:] if path.is_file() else []
            path.write_text('\n'.join([*rows, json.dumps({'at': time.time(), **row}, ensure_ascii=False)]) + '\n')

    def sprout(self, request):
        kind = QWebEngineNewWindowRequest.DestinationType
        w = self.window_.shell.main() if self.window_.web else self.window_       # lo que abre una web-aplicación va al navegador
        tab = w.new_tab('', request.destination() != kind.InNewBackgroundTab, after=self)
        tab.url = request.requestedUrl().toString()
        tab.make()
        request.openIn(tab.view.page())
        if request.destination() != kind.InNewBackgroundTab:
            w.go(tab)
        if w is not self.window_:
            w.activateWindow()

    def wants(self, permission):
        what = ASKS.get(permission.permissionType())
        if not what:
            return permission.deny()
        permission = QWebEnginePermission(permission)   # el que llega solo vale durante esta llamada
        self.window_.ask_bar(f'{spoken(permission.origin())} quiere {what}.', (('Permitir', lambda: permission.isValid() and permission.grant()), ('No', lambda: permission.isValid() and permission.deny())), self, lambda: permission.isValid() and permission.deny())

    def wants_screen(self, request):
        screens = request.screensModel()
        if not screens.rowCount():
            return request.cancel()
        # Esta petición no se puede guardar para luego: se contesta aquí mismo.
        from archivos import ask
        if ask(self.window_, 'Compartir la pantalla', f'{spoken(self.url)} quiere ver tu pantalla.', (('no', 'No', 'mini'), ('si', 'Enseñar la pantalla', 'primary'))) == 'si':
            request.selectScreen(screens.index(0, 0))
        else:
            request.cancel()

    def fell(self, how, _code):
        if how != QWebEnginePage.RenderProcessTerminationStatus.NormalTerminationStatus:
            self.bad = 'Esta página se ha caído. Las demás siguen bien.'
            self.window_.told(self)
            self.window_.ask_bar(self.bad, (('Volver a cargar', self.window_.reload),), self)

    def login(self, url, auth):
        from PyQt6.QtWidgets import QDialog, QDialogButtonBox
        box = QDialog(self.window_)
        box.setWindowTitle('Identifícate')
        col = QVBoxLayout(box)
        col.addWidget(label(f'{spoken(url)} pide usuario y contraseña.' + ('' if url.scheme() == 'https' else ' La conexión no va cifrada.'), '', True))
        user, key = QLineEdit(), QLineEdit()
        key.setEchoMode(QLineEdit.EchoMode.Password)
        for text, w in (('Usuario', user), ('Contraseña', key)):
            col.addWidget(label(text, 'muted'))
            col.addWidget(w)
        ends = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        ends.addButton('Entrar', QDialogButtonBox.ButtonRole.AcceptRole)
        ends.accepted.connect(box.accept)
        ends.rejected.connect(box.reject)
        col.addWidget(ends)
        if box.exec():
            auth.setUser(user.text())
            auth.setPassword(key.text())

    def shut_reader(self):
        if self.read:
            self.read.deleteLater()
            self.read = None

    def asleep(self):
        return bool(self.url) and (self.view is None or self.view.page().lifecycleState() == QWebEnginePage.LifecycleState.Discarded)

    def audible(self):
        return bool(self.view and self.view.page().recentlyAudible())

    def doze(self):
        """Suelta la memoria de la página. Lo que suena, se comparte o está a medio escribir no se duerme."""
        page = self.view and self.view.page()
        if not page or self.view.isVisible() or page.lifecycleState() == QWebEnginePage.LifecycleState.Discarded or self.audible() or self.load < 100 or page.recommendedState() == QWebEnginePage.LifecycleState.Active:
            return False
        page.setLifecycleState(QWebEnginePage.LifecycleState.Discarded)
        return True

    def end(self):
        self.shut_reader()
        if self.floating:
            glass, self.floating = self.floating, None
            glass.close()
            glass.deleteLater()
        self.window_.shell.lights.pop(self, None)
        if self.view:
            self.view.stop()
            self.view.setParent(None)
            self.view.deleteLater()
            self.view = None
        self.deleteLater()


# ---------- la vidriera de pestañas ----------
class Vidriera(QWidget):
    """Cada pestaña es un cristal del color de su web. Dormida, se queda mate."""
    HIGH, HEAD = 40, 24

    def __init__(self, window):
        super().__init__()
        self.window_, self.over, self.held, self.y0, self.top, self.shut = window, None, None, 0, 0, set()
        self.marks, self.moving, self.drop, self.edit = set(), False, None, None       # elegidas · arrastrando · dónde caería · nombre a medias
        self.setMouseTracking(True)
        self.setAccessibleName('Pestañas')
        self.setMinimumHeight(60)

    def lay(self):
        """[(rectángulo, pestaña o nombre del grupo)] de arriba abajo. De un grupo plegado solo se ve lo que miras."""
        out, y, now, w = [], 1 - self.top, '', self.width() - 3
        for tab in self.window_.tabs:
            if tab.group != now:
                now = tab.group
                if now:
                    out.append((QRectF(1, y, w, self.HEAD), now))
                    y += self.HEAD + 4
            if not now or now not in self.shut or tab in self.window_.shown:
                side = 7 if now and self.width() >= 90 else 0
                out.append((QRectF(1 + side, y, w - side, self.HIGH), tab))
                y += self.HIGH + 5
        self.deep = y + self.top
        return out

    def at(self, pos):
        return next((x for r, x in self.lay() if r.contains(pos)), None)

    def fold(self, name):
        (self.shut.discard if name in self.shut else self.shut.add)(name)
        self.top = 0
        self.update()

    def head(self, p, r, name, font):
        """El plomo que junta un grupo: su color, su nombre y cuántas lleva."""
        color, narrow = QColor(self.window_.hue(name)), r.width() < 90
        p.setPen(Qt.PenStyle.NoPen)
        color.setAlpha(210 if name == self.over else 150)
        p.setBrush(color)
        y = r.center().y()
        if narrow:
            p.drawRoundedRect(QRectF(r.x() + 2, y - 9, r.width() - 4, 18), 7, 7)        # estrecha: sus primeras letras
            font.setWeight(QFont.Weight.Bold)
            small = QFont(font)
            small.setPixelSize(10)
            p.setFont(small)
            p.setPen(readable(self.window_.hue(name)))
            text = name if len(name) < 6 else name[:4] + '.'
            return p.drawText(r, Qt.AlignmentFlag.AlignCenter, text if name not in self.shut else str(sum(t.group == name for t in self.window_.tabs)) + ' ›')
        turn = [(0, -4), (8, -4), (4, 4)] if name not in self.shut else [(0, -4), (7, 0), (0, 4)]
        p.drawPolygon(QPolygonF([QPointF(r.x() + 5 + a, y + b) for a, b in turn]))
        font.setWeight(QFont.Weight.Bold)
        p.setFont(font)
        p.setPen(ink())
        many = sum(t.group == name for t in self.window_.tabs)
        text = p.fontMetrics().elidedText(name, Qt.TextElideMode.ElideRight, int(r.width() - 54))
        p.drawText(QRectF(r.x() + 20, r.y(), r.width() - 50, r.height()), Qt.AlignmentFlag.AlignVCenter, text)
        p.drawText(QRectF(r.x(), r.y(), r.width() - 8, r.height()), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, str(many))
        x = r.x() + 26 + p.fontMetrics().horizontalAdvance(text)
        p.setPen(QPen(color, 2))
        p.drawLine(QPointF(x, y), QPointF(max(x, r.right() - 26), y))
        return None

    def paintEvent(self, _):
        p, w = QPainter(self), self.window_
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        narrow, font = self.width() < 90, QFont(self.font())
        font.setPixelSize(12)
        carried = self.load() if self.moving else ()
        for k, (r, tab) in enumerate(self.lay()):
            if r.bottom() < 0 or r.top() > self.height():
                continue
            if isinstance(tab, str):
                p.setOpacity(1)
                self.head(p, r, tab, font)
                continue
            here, sleeping = tab in w.shown, tab.asleep()
            p.setOpacity(.4 if self.moving and tab in carried else .55 if sleeping and not here and tab is not self.over else 1)
            plate(p, r, QColor(tab.color), k, 1.0 if here else .30 if sleeping else .55, here or tab is self.over, 11)
            if tab.group:                                # el hilo de plomo que las une a su grupo
                p.setPen(QPen(QColor(w.hue(tab.group)), 2.4, cap=Qt.PenCapStyle.RoundCap))
                p.drawLine(QPointF(2.5, r.top() + 3), QPointF(2.5, r.bottom() - 3))
            if tab in self.marks:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 143, 107, 90))
                p.drawRoundedRect(r.adjusted(1, 1, -1, -1), 11, 11)
            if here:
                p.setPen(QPen(QColor('#ff8f6b'), 2))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(r.adjusted(1, 1, -1, -1), 11, 11)
            spot = QRectF(r.x() + (r.width() - 18) / 2 if narrow else r.x() + 11, r.center().y() - 9, 18, 18)
            if tab.icon.isNull():
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(tab.color))
                p.drawPolygon(QPolygonF([QPointF(spot.center().x(), spot.top()), QPointF(spot.right(), spot.center().y()), QPointF(spot.center().x(), spot.bottom()), QPointF(spot.left(), spot.center().y())]))
            else:
                tab.icon.paint(p, spot.toRect())
            if tab.load < 100:
                p.setPen(QPen(QColor('#ff8f6b'), 2.4, cap=Qt.PenCapStyle.RoundCap))
                p.drawLine(QPointF(r.left() + 10, r.bottom() - 3), QPointF(r.left() + 10 + (r.width() - 20) * tab.load / 100, r.bottom() - 3))
            if not narrow:
                p.setPen(ink())
                font.setWeight(QFont.Weight.DemiBold if here else QFont.Weight.Medium)
                p.setFont(font)
                room = r.width() - 40 - (24 if tab is self.over else 8) - (18 if tab.audible() else 0)
                p.drawText(QRectF(r.x() + 37, r.y(), room, r.height()), Qt.AlignmentFlag.AlignVCenter, p.fontMetrics().elidedText(tab.title or spoken(tab.url) or 'Página nueva', Qt.TextElideMode.ElideRight, int(room)))
                if tab.audible():
                    self.notes(p, QPointF(r.right() - (40 if tab is self.over else 18), r.center().y()), tab.view.page().isAudioMuted())
                if tab is self.over:
                    p.setPen(QPen(ink(), 1.6, cap=Qt.PenCapStyle.RoundCap))
                    c = QPointF(r.right() - 16, r.center().y())
                    p.drawLine(c + QPointF(-4, -4), c + QPointF(4, 4))
                    p.drawLine(c + QPointF(-4, 4), c + QPointF(4, -4))
        if self.drop:
            self.paint_aim(p)
        p.end()

    @staticmethod
    def notes(p, c, mute):
        p.setPen(QPen(ink(), 1.6, cap=Qt.PenCapStyle.RoundCap))
        for k, h in enumerate((3, 6, 4)):
            p.drawLine(c + QPointF(k * 4 - 4, 1 if mute else -h), c + QPointF(k * 4 - 4, 1 if mute else h))

    # ----- arrastrar: entre dos se coloca, encima de una se juntan -----
    def load(self):
        """Lo que llevas en la mano: una pestaña, todas las elegidas o un grupo entero."""
        w = self.window_
        if isinstance(self.held, str):
            return [t for t in w.tabs if t.group == self.held]
        return [t for t in w.tabs if t in self.marks] if self.held in self.marks else [self.held]

    def aim(self, y):
        """(cómo, sobre quién) quedaría si lo sueltas a esa altura."""
        mine, whole, rows, tabs = self.load(), isinstance(self.held, str), self.lay(), self.window_.tabs
        for r, x in rows:
            if not r.top() - 3 <= y <= r.bottom() + 3:
                continue
            f, name = (y - r.top()) / r.height(), x if isinstance(x, str) else x.group
            if x in mine or whole and name == self.held:
                return None
            if whole and name:                           # un grupo no entra en otro: va delante o detrás
                many = [t for t in tabs if t.group == name]
                return ('antes', many[0]) if isinstance(x, str) or many.index(x) < len(many) / 2 else ('tras', many[-1])
            if isinstance(x, str):
                return ('sobre' if f < .3 else 'grupo', x)
            return ('con' if .3 < f < .7 and not whole else 'antes' if f < .5 else 'tras', x)
        return ('fin', None) if rows and y > rows[-1][0].bottom() else None

    def paint_aim(self, p):
        how, x = self.drop
        p.setOpacity(1)
        p.setPen(QPen(QColor('#ff8f6b'), 2.6, cap=Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        rows = self.lay()
        r = next((r for r, y in rows if y is x or y == x), None) if x is not None else rows[-1][0]
        if r is None:                                    # dentro de un grupo plegado: se marca su cabecera
            r, how = next(((r, 'grupo') for r, y in rows if y == x.group), (None, ''))
        if r is None:
            return
        if how in ('con', 'grupo'):
            p.drawRoundedRect(r.adjusted(1, 1, -1, -1), 11, 11)
        else:
            y = max(2, r.top() - 3 if how in ('antes', 'sobre') else r.bottom() + 2.5)
            p.drawLine(QPointF(r.left() + 6 if how != 'sobre' and how != 'fin' else 7, y), QPointF(r.right() - 6, y))

    def mouseMoveEvent(self, event):
        at = event.position()
        if self.held is not None and event.buttons() & Qt.MouseButton.LeftButton:
            if not self.moving and abs(at.y() - self.y0) > 8:
                self.moving = True
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
            if self.moving:
                if at.y() < 22 or at.y() > self.height() - 22:
                    self.top = min(max(0, round(self.deep) - self.height()), max(0, self.top + (-9 if at.y() < 22 else 9)))
                self.drop, self.over = self.aim(at.y()), None
                self.setToolTip('')
                return self.update()
        spot = self.at(at)
        if spot is not self.over:
            self.over = spot
            self.setToolTip('' if spot is None else spot + ('\nClic: desplegar' if spot in self.shut else '\nClic: plegar') + ' · Doble clic: cambiar el nombre\nArrástralo para mover el grupo entero' if isinstance(spot, str) else (spot.title or 'Página nueva') + ('\n' + spoken(spot.url) if spot.url else '') + ('\nDormida: no ocupa memoria' if spot.asleep() else ''))
        return self.update()

    def leaveEvent(self, _):
        self.over = None
        self.update()

    def mousePressEvent(self, event):
        tab, x, left = self.at(event.position()), self.width() - event.position().x(), event.button() == Qt.MouseButton.LeftButton
        keys = event.modifiers()
        if tab is None:
            self.marks = set()
            return self.update()
        if isinstance(tab, str):
            if left:
                self.held, self.y0 = tab, event.position().y()
            return None
        w = self.window_
        if left and keys & Qt.KeyboardModifier.ControlModifier:             # elegir varias
            self.marks = self.marks or ({w.tab} if w.tab and w.tab is not tab else set())
            self.marks ^= {tab}
        elif left and keys & Qt.KeyboardModifier.ShiftModifier and w.tab:
            a, b = sorted((w.tabs.index(w.tab), w.tabs.index(tab)))
            self.marks = set(w.tabs[a:b + 1])
        elif event.button() == Qt.MouseButton.MiddleButton or left and self.width() >= 90 and x < 28:
            w.close_tab(tab)
        elif left and self.width() >= 90 and tab.audible() and x < 52:
            tab.view.page().setAudioMuted(not tab.view.page().isAudioMuted())
        elif left:
            self.held, self.y0 = tab, event.position().y()
            if tab not in self.marks:
                self.marks = set()
                w.go(tab)
        return self.update()

    def mouseReleaseEvent(self, _):
        held, moved, drop, mine = self.held, self.moving, self.drop, self.load() if self.held is not None else []
        self.held, self.moving, self.drop = None, False, None
        self.unsetCursor()
        if held is None:
            return
        if moved:
            if drop:
                self.window_.put_tabs(mine, *drop, whole=isinstance(held, str))
                self.marks = set()
        elif isinstance(held, str):
            self.fold(held)
        elif held in self.marks:                         # un clic sin más en una elegida: ir a ella
            self.marks = set()
            self.window_.go(held)
        self.update()

    def mouseDoubleClickEvent(self, event):
        spot = self.at(event.position())
        if spot is None:
            self.window_.new_tab()
        elif isinstance(spot, str):
            self.held = None
            self.shut.discard(spot)                      # el primer clic lo había plegado
            self.rename(spot)

    def rename(self, name):
        """El nombre, escrito ahí mismo. Con la columna estrecha no cabe: se pregunta."""
        self.stop_edit()
        r = next((r for r, x in self.lay() if x == name), None)
        if r is None or self.width() < 90:
            return self.window_.name_group(name)
        e = self.edit = QLineEdit(name, self)
        e.setAccessibleName('Nombre del grupo')
        e.setMaxLength(30)
        e.setStyleSheet(f'QLineEdit{{background:{"#143645" if vitral.dark() else "#ffffff"};border:1.5px solid #ff8f6b;border-radius:7px;padding:0 6px;font-size:12px;}}')
        e.setGeometry(r.toRect().adjusted(16, -1, -2, 1))
        e.show()
        e.setFocus()
        e.selectAll()

        def done():
            if e is self.edit:
                text = e.text()
                self.stop_edit()
                self.window_.call_group(name, text)
        e.editingFinished.connect(done)
        return None

    def stop_edit(self):
        e, self.edit = self.edit, None
        if e is not None:
            e.hide()
            e.deleteLater()

    def wheelEvent(self, event):
        if self.edit is not None:
            self.edit.clearFocus()                       # lo escrito se queda; la casilla no baila con la lista
        self.lay()
        most = max(0, self.deep - self.height())
        self.top = min(most, max(0, self.top - event.angleDelta().y() // 2))
        self.update()

    def show_tab(self, tab):
        r = next((r for r, x in self.lay() if x is tab), None)
        if r:
            self.top += round(min(0, r.top() - 2) + max(0, r.bottom() + 4 - self.height()))
            self.top = max(0, min(self.top, max(0, round(self.deep) - self.height())))
        self.update()

    def contextMenuEvent(self, event):
        spot = self.at(QPointF(event.pos()))
        w, menu = self.window_, QMenu(self)
        if isinstance(spot, str):
            for text, fn in w.group_rows(spot):
                menu.addAction(text, fn)
            sub = menu.addMenu('Color')
            for name, c in vitral_colors():
                sub.addAction(vitral_dot(c), name + ('  ✓' if c == w.hue(spot) else ''), lambda c=c: (w.colors.__setitem__(spot, c), self.update()))
            menu.addSeparator()
        elif spot is not None and spot in self.marks and len(self.marks) > 1:
            many = [t for t in w.tabs if t in self.marks]
            w.group_menu(menu.addMenu(f'Agrupar estas {len(many)}'), many)
            menu.addAction('Preguntar a todas…', lambda: extra.Varias(w, many))
            menu.addAction('Dormir', lambda: ([t.doze() for t in many if t not in w.shown], self.update()))
            menu.addAction(f'Cerrar estas {len(many)}', lambda: [w.close_tab(t) for t in many])
            menu.addSeparator()
        elif spot is not None:
            tab = spot
            w.group_menu(menu.addMenu('Llevar al grupo'), [tab])
            menu.addAction('Ver al lado de la actual', lambda: w.pair(tab)).setEnabled(tab is not w.tab)
            menu.addAction('Duplicar', lambda: w.new_tab(tab.url))
            menu.addAction('Dormir ahora', lambda: (tab.doze(), self.update())).setEnabled(tab not in w.shown and not tab.asleep())
            menu.addAction('Cerrar', lambda: w.close_tab(tab))
            menu.addAction('Cerrar las demás', lambda: [w.close_tab(t) for t in list(w.tabs) if t is not tab])
        menu.addAction('Página nueva', w.new_tab)
        menu.addAction('Recuperar la última cerrada', w.reopen).setEnabled(bool(w.gone))
        menu.addSeparator()
        w.how_menu(menu.addMenu('Agrupar las pestañas'))
        menu.addAction('Extender las pestañas' if self.width() < 90 else 'Contraer las pestañas', w.flip_side)
        menu.exec(event.globalPos())


# ---------- página nueva ----------
class Loseta(QPushButton):
    def __init__(self, name, url, go, seed):
        super().__init__()
        self.name, self.url, self.seed = name, url, seed
        self.setFixedHeight(84)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(name)
        self.setToolTip(spoken(url))
        self.clicked.connect(lambda: go(url))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = tint(motor.host(self.url))
        plate(p, QRectF(self.rect()).adjusted(2, 2, -2, -2), QColor(color), self.seed, 1.0, self.underMouse() or self.hasFocus(), 16)
        font = QFont(self.font())
        font.setPixelSize(24)
        font.setWeight(QFont.Weight.Bold)
        p.setFont(font)
        p.setPen(ink())
        name = motor.host(self.url)
        p.drawText(QRectF(14, 9, self.width() - 28, 32), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, (name[:1] or self.name[:1]).upper())
        font.setPixelSize(12)
        font.setWeight(QFont.Weight.DemiBold)
        p.setFont(font)
        p.drawText(QRectF(14, 48, self.width() - 28, 24), Qt.AlignmentFlag.AlignVCenter, p.fontMetrics().elidedText(self.name, Qt.TextElideMode.ElideRight, self.width() - 28))


class Portada(QWidget):
    """Página nueva: sin web por debajo, así que no gasta un proceso."""

    def __init__(self, window):
        super().__init__()
        self.window_ = window
        self.col = QVBoxLayout(self)
        self.col.setContentsMargins(40, 0, 40, 0)
        self.col.setSpacing(16)
        self.col.addStretch(2)
        self.seal = QWidget()
        self.seal.setFixedHeight(110)
        self.seal.paintEvent = self.draw_seal
        self.col.addWidget(self.seal)
        self.say = label('', '', True)
        self.say.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.say.setStyleSheet('font-size:15px;font-weight:600;')
        self.col.addWidget(self.say)
        self.box = QWidget()
        self.grid = QGridLayout(self.box)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(10)
        self.box.setMaximumWidth(760)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(self.box, 20)
        row.addStretch()
        self.col.addLayout(row)
        self.col.addStretch(3)

    def draw_seal(self, _):
        p = QPainter(self.seal)
        ciudad.seal(p, QPointF(self.seal.width() / 2, 55), 40, .3, .35, ink().name(), '#9b6be0' if self.window_.private else '#ff8f6b')
        p.end()

    def fill(self):
        while self.grid.count():
            self.grid.takeAt(0).widget().deleteLater()
        if self.window_.tab and self.window_.tab.floating:
            self.say.setText('Este vídeo está flotando. Pulsa «Volver» en su ventana para traerlo aquí.')
            return
        if self.window_.private:
            self.say.setText('Ventana privada. Al cerrarla no queda historial ni sesiones. Tu proveedor y las webs sí te ven.')
            return
        rows, seen = [], set()
        for url, name in (saved := motor.marks())[:4] + motor.often(8) + saved[4:8]:
            if motor.host(url) not in seen:
                seen.add(motor.host(url))
                rows.append((name, url))
        self.say.setText('¿A dónde vamos?' if rows else 'Escribe arriba una dirección o lo que buscas. Con la estrella guardas las webs que quieras tener aquí.')
        across = 4 if self.width() > 620 else 2
        for k, (name, url) in enumerate(rows[:8]):
            self.grid.addWidget(Loseta(name, url, self.window_.to, k), k // across, k % across)
        for c in range(4):
            self.grid.setColumnStretch(c, 1 if c < across else 0)


# ---------- direcciones ----------
class Direccion(QLineEdit):
    def __init__(self, window):
        super().__init__()
        self.window_, self.fresh = window, False
        self.setPlaceholderText('Busca o escribe una dirección')
        self.setAccessibleName('Dirección')
        self.list = QListWidget(window)
        self.list.setObjectName('opaco')
        self.list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.itemClicked.connect(lambda i: self.take(i.data(Qt.ItemDataRole.UserRole)))
        self.list.hide()
        self.textEdited.connect(self.guess)
        self.returnPressed.connect(self.enter)

    def guess(self, text):
        self.list.clear()
        rows = [] if self.window_.private and not text else motor.suggest(text)
        if text.strip():
            target = motor.where(text)
            going = QListWidgetItem(('Ir a ' + spoken(target)) if ' ' not in text.strip() and not any(target.startswith(s[1]) for s in motor.SEARCH.values()) else f'Buscar «{text.strip()}» en ' + next((s[0] for s in motor.SEARCH.values() if target.startswith(s[1])), ''))
            going.setData(Qt.ItemDataRole.UserRole, target)
            self.list.addItem(going)
        for url, title, saved in rows:
            item = QListWidgetItem(('★  ' if saved else '') + title[:90] + '   ' + spoken(url))
            item.setData(Qt.ItemDataRole.UserRole, url)
            item.setToolTip(url)
            self.list.addItem(item)
        if not self.list.count():
            return self.list.hide()
        spot = self.mapTo(self.window_, QPoint(0, self.height() + 5))
        self.list.setGeometry(QRect(spot, QSize(self.width(), min(330, self.list.sizeHintForRow(0) * self.list.count() + 16))))
        self.list.setCurrentRow(0)
        self.list.show()
        self.list.raise_()

    def enter(self):
        item = self.list.currentItem() if self.list.isVisible() else None
        self.take(item.data(Qt.ItemDataRole.UserRole) if item else motor.where(self.text()))

    def take(self, url):
        self.list.hide()
        if url:
            self.window_.to(url)

    def keyPressEvent(self, event):
        step = {Qt.Key.Key_Down: 1, Qt.Key.Key_Up: -1}.get(event.key())
        if step and self.list.isVisible():
            self.list.setCurrentRow((self.list.currentRow() + step) % self.list.count())
        elif event.key() == Qt.Key.Key_Escape:
            self.list.hide()
            self.rest()
            self.window_.focus_page()
        elif event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and event.modifiers() & Qt.KeyboardModifier.AltModifier:
            self.list.hide()
            self.window_.new_tab(motor.where(self.text()))
        else:
            super().keyPressEvent(event)

    def rest(self):
        """En reposo enseña de quién es la página; al tocar, la dirección entera."""
        tab = self.window_.tab
        self.setText(tab.url if tab and self.hasFocus() else spoken(tab.url) if tab and tab.url else '')
        self.setCursorPosition(0)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.rest()
        QTimer.singleShot(0, self.selectAll)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        QTimer.singleShot(120, self.list.hide)
        self.rest()


# ---------- la ventana ----------
class Ventana(QWidget):
    def __init__(self, shell, private=False, web=None):
        super().__init__()
        self.web = web                                   # {'id', 'nombre', 'url'}: esta ventana es una aplicación
        self.shell, self.private, self.tabs, self.shown, self.tab, self.gone = shell, private, [], [], None, []
        self.profile = shell.hidden() if private else shell.profile
        self.setObjectName('archivos')
        self.setWindowTitle('Navegador')
        self.setStyleSheet(vitral.sheet())
        self.resize(1200, 760)
        self.setMinimumSize(420, 340)
        root = QHBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(10)
        self.side = QFrame()
        rail = QVBoxLayout(self.side)
        rail.setContentsMargins(0, 0, 0, 0)
        rail.setSpacing(8)
        self.b_side = button('☰', self.flip_side, 'Contraer o extender las pestañas (Ctrl+B)')
        self.b_side.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        rail.addWidget(self.b_side)
        self.rail = Vidriera(self)
        rail.addWidget(self.rail, 1)
        self.b_new = button('+  Página nueva', self.new_tab, 'Página nueva (Ctrl+T)')
        rail.addWidget(self.b_new)
        root.addWidget(self.side)
        main = QVBoxLayout()
        main.setSpacing(8)
        root.addLayout(main, 1)
        self.top = QWidget()
        row = QHBoxLayout(self.top)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        self.b_back, self.b_forth, self.b_load = button('‹', self.back, 'Atrás (Alt+←)'), button('›', self.forth, 'Adelante (Alt+→)'), button('↻', self.reload, 'Volver a cargar (F5)')
        for b in (self.b_back, self.b_forth, self.b_load):
            b.setStyleSheet('font-size:18px;padding:2px 9px;')
            row.addWidget(b)
        self.place = Direccion(self)
        row.addWidget(self.place, 1)
        self.b_star = button('☆', self.star, 'Guardar esta página (Ctrl+D)', check=True)
        self.b_shield = button('Escudo', self.shield_menu, 'Rastreadores y anuncios parados en esta página')
        self.b_read = button('Leer', self.read, 'Solo el texto, sin ruido (F9)', check=True)
        self.b_ask = button('Preguntar', self.ask_city, 'Lleva la página a la conversación. No se envía hasta que tú lo digas')
        self.b_float = button('Flotar', lambda: extra.float_video(self, self.tab), 'El vídeo, en una ventana de cristal encima de todo', check=True)
        self.b_more = button('⋯', self.more, 'Más')
        for b in (self.b_float, self.b_star, self.b_shield, self.b_read, self.b_ask, self.b_more):
            row.addWidget(b)
        main.addWidget(self.top)
        self.band = QFrame()
        self.band.setObjectName('card')
        line = QHBoxLayout(self.band)
        line.setContentsMargins(14, 6, 8, 6)
        self.band_text = label('', '', True)
        line.addWidget(self.band_text, 1)
        self.band_row = QHBoxLayout()
        line.addLayout(self.band_row)
        self.band.hide()
        main.addWidget(self.band)
        self.seek = QFrame()
        self.seek.setObjectName('card')
        line = QHBoxLayout(self.seek)
        line.setContentsMargins(10, 5, 8, 5)
        self.seek_text, self.seek_count = QLineEdit(), label('', 'muted')
        self.seek_text.setPlaceholderText('Buscar en la página')
        self.seek_text.textChanged.connect(lambda _: self.find())
        self.seek_text.returnPressed.connect(self.find)
        line.addWidget(self.seek_text, 1)
        line.addWidget(self.seek_count)
        for text, fn, tip in (('↑', lambda: self.find(True), 'Anterior'), ('↓', self.find, 'Siguiente'), ('✕', self.end_find, 'Cerrar')):
            line.addWidget(button(text, fn, tip))
        self.seek.hide()
        main.addWidget(self.seek)
        self.pile = QSplitter(Qt.Orientation.Horizontal)
        self.pile.setChildrenCollapsible(False)
        self.pile.setHandleWidth(8)
        main.addWidget(self.pile, 1)
        self.front = Portada(self)
        self.pile.addWidget(self.front)
        self.status = label('', 'tejaTexto')
        self.status.setParent(self)
        self.status.setObjectName('opaco')
        self.status.setContentsMargins(10, 4, 10, 4)
        self.status.hide()
        self.downs = Descargas(self)
        self.waiting, self.full = [], False
        self.colors, self.slim, self.roomy = {}, None, None     # color de cada grupo · pestañas estrechas, si lo has dicho en esta ventana
        self.sorter = QTimer(self, singleShot=True, interval=1200)
        self.sorter.timeout.connect(self.sort)
        self.keys()
        self.show_downs = lambda: self.downs.flip()

    # ----- teclado -----
    def keys(self):
        for keys, fn in ((('Ctrl+T',), self.new_tab), (('Ctrl+W', 'Ctrl+F4'), lambda: self.close_tab(self.tab)), (('Ctrl+Shift+T',), self.reopen), (('Ctrl+B',), self.flip_side), (('Ctrl+L', 'Alt+D', 'F6'), self.place.setFocus), (('Alt+Left', 'Back'), self.back), (('Alt+Right', 'Forward'), self.forth),
                         (('F5', 'Ctrl+R'), self.reload), (('Ctrl+F5', 'Ctrl+Shift+R'), lambda: self.reload(True)), (('Ctrl+F', 'F3'), self.begin_find), (('Ctrl+D',), self.star), (('F9',), self.read), (('Ctrl+H',), self.history), (('Ctrl+J',), self.show_down_list), (('Ctrl+P',), self.pdf),
                         (('Ctrl+N',), lambda: self.shell.open([])), (('Ctrl+Shift+N', 'Ctrl+Shift+P'), lambda: self.shell.open([], True)), (('Ctrl++', 'Ctrl+='), lambda: self.zoom(.1)), (('Ctrl+-',), lambda: self.zoom(-.1)), (('Ctrl+0',), lambda: self.zoom(0)), (('F12', 'Ctrl+Shift+I'), self.inside),
                         (('Ctrl+Tab', 'Ctrl+PgDown'), lambda: self.step(1)), (('Ctrl+Shift+Tab', 'Ctrl+PgUp'), lambda: self.step(-1)), (('F11',), lambda: self.whole(not self.full)), (('Escape',), self.escape), (('Ctrl+Q',), self.close),
                         *(((f'Ctrl+{n}',), lambda n=n: self.go(self.tabs[min(n, len(self.tabs)) - 1 if n < 9 else -1])) for n in range(1, 10))):
            act = QAction(self)
            act.setShortcuts([QKeySequence(k) for k in keys])
            act.triggered.connect(lambda _=False, f=fn: f())
            self.addAction(act)

    def escape(self):
        if self.full:
            page = self.tab and self.tab.view and self.tab.view.page()
            if page:
                page.triggerAction(QWebEnginePage.WebAction.ExitFullScreen)
            self.whole(False)
        elif self.seek.isVisible():
            self.end_find()
        elif self.tab and self.tab.read:
            self.read()
        elif self.tab and self.tab.view:
            self.tab.view.stop()

    # ----- pestañas -----
    def new_tab(self, url='', go=True, title='', after=None):
        tab = Pestana(self, url, title)
        if after in self.tabs and after.fixed:
            tab.group, tab.fixed = after.group, True     # lo que sale de una pestaña de tu grupo sigue en él
        k = self.tabs.index(after) + 1 if after in self.tabs else len(self.tabs)
        self.tabs.insert(k, tab)
        if go:
            self.go(tab)
            if not url:
                self.place.setFocus()
        elif url:
            tab.wake()
        self.sort_soon()
        self.rail.update()
        return tab

    # ----- grupos -----
    def groups(self):
        return list(dict.fromkeys(t.group for t in self.tabs if t.group))

    def sort_soon(self):
        self.sorter.start()

    def sort(self):
        """Junta las que van de lo mismo. Las que has colocado tú no se tocan."""
        if self.rail.held is not None or self.rail.edit is not None or self.web:
            return None if self.web else self.sorter.start()
        s = motor.settings()
        if s['juntar']:
            what = motor.host if s['por'] == 'web' else motor.topic
            about = {t: what(t.url)[:30] for t in self.tabs if not t.fixed}
            many = [*about.values(), *(t.group for t in self.tabs if t.fixed)]
            for t, name in about.items():
                t.group = name if name and many.count(name) > 1 else ''
        else:
            for t in self.tabs:
                t.group = t.group if t.fixed else ''
        return self.arrange()

    def arrange(self):
        """Las de un grupo, seguidas, donde esté la primera."""
        out = []
        for t in self.tabs:
            if t not in out:
                out += [x for x in self.tabs if x.group == t.group] if t.group else [t]
        self.tabs[:] = out
        self.rail.update()

    def regroup(self, tabs, name):
        for t in tabs:
            t.group, t.fixed = name, True
        self.rail.marks = set()
        self.arrange()

    def hue(self, name):
        return self.colors.get(name) or tint(name)

    def name_group(self, old):
        from PyQt6.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, 'Grupo', 'Nombre:', text=old)
        if ok:
            self.call_group(old, name)

    def call_group(self, old, name):
        """Otro nombre: conserva su color y si estaba plegado. Con el de otro grupo, se juntan."""
        name = ' '.join(name.split())[:30]
        if not name:
            return
        new = name not in self.groups()
        for t in self.tabs:
            if t.group == old:
                t.group, t.fixed = name, True
        if new and name != old:
            self.colors[name] = self.hue(old)
            if old in self.rail.shut:
                self.rail.shut.add(name)
        self.rail.shut.discard(old) if name != old else None
        self.arrange()

    def new_group(self, tabs):
        """Un grupo con esas, y el nombre listo para escribir encima."""
        about, taken, k = {motor.topic(t.url) for t in tabs}, self.groups(), 2
        base = name = about.pop() if len(about) == 1 and '' not in about else 'Grupo'
        while name in taken:
            name, k = f'{base} {k}', k + 1
        used = [self.hue(g) for g in taken]
        self.colors[name] = next((c for c in TINTS if c not in used), tint(name))
        for t in tabs:
            t.group, t.fixed = name, True
        self.rail.marks = set()
        self.arrange()
        self.rail.rename(name)

    def put_tabs(self, tabs, how, x=None, whole=False):
        """Soltar unas pestañas: 'con' otra (se juntan), en un 'grupo', 'sobre' él, 'antes' o 'tras' una, o al 'fin'."""
        rest = [t for t in self.tabs if t not in tabs]
        if how == 'fin':
            group, k = '', len(rest)
        elif how in ('grupo', 'sobre'):
            k = next((k for k, t in enumerate(rest) if t.group == x), None)
            if k is None:
                return
            group = x if how == 'grupo' else ''
        else:
            group, k = x.group, rest.index(x) + (how != 'antes')
        self.tabs[:] = rest[:k] + tabs + rest[k:]
        if how == 'con' and not x.group:
            return self.new_group([x, *tabs])
        for t in tabs:
            if not whole and t.group != group:
                t.group, t.fixed = group, True           # lo has decidido tú: no se mueve sola
        self.arrange()

    def group_menu(self, menu, tabs):
        for name in self.groups():
            menu.addAction(vitral_dot(self.hue(name)), name, lambda n=name: self.regroup(tabs, n)).setEnabled(any(t.group != name for t in tabs))
        menu.addAction('Grupo nuevo…', lambda: self.new_group(tabs))
        if any(t.group for t in tabs):
            menu.addAction('Sacarla de su grupo' if len(tabs) == 1 else 'Sacarlas de su grupo', lambda: self.regroup(tabs, ''))

    def how_menu(self, menu):
        """Quién hace los grupos: Ágora por temas, por web, o solo tú. Los que has hecho tú se quedan siempre."""
        s = motor.settings()
        now = s['por'] if s['juntar'] else 'yo'
        for key, text in (('tema', 'Por temas'), ('web', 'Por web'), ('yo', 'Solo los que haga yo')):
            act = menu.addAction(text, lambda k=key: (motor.configure(juntar=k != 'yo', **({} if k == 'yo' else {'por': k})), [w.sort() for w in self.shell.windows]))
            act.setCheckable(True)
            act.setChecked(now == key)

    def flip_side(self):
        if self.web:
            return
        self.slim = self.rail.width() >= 90
        if self.width() >= 860:                          # en una ventana pequeña vale solo para ella; en una grande, se recuerda
            motor.configure(estrecha=self.slim)
        self.fit()
        self.rail.stop_edit()
        self.rail.top = 0
        self.rail.update()

    def group_rows(self, name):
        mine = [t for t in self.tabs if t.group == name]

        def table():
            try:
                extra.save_table(name, mine)
                self.ask_bar(f'La mesa «{name}» está guardada. La montas desde Mesas.', ())
            except (ValueError, OSError) as error:
                self.ask_bar(str(error), ())

        def apart():
            w = Ventana(self.shell)
            self.shell.windows.append(w)
            w.show()
            for t in mine:
                x = Pestana(w, t.url, t.title)
                x.group, x.fixed, x.icon, x.color = name, True, t.icon, t.color
                w.colors[name] = self.hue(name)
                w.tabs.append(x)
            w.go(w.tabs[0])
            for t in mine:
                self.close_tab(t)
        rows = [('Desplegar' if name in self.rail.shut else 'Plegar', lambda: self.rail.fold(name)), ('Preguntar a todas…', lambda: extra.Varias(self, mine))]
        if not self.private:
            rows.append(('Guardar como mesa', table))
        if not self.private and len(mine) < len(self.tabs):
            rows.append(('A su propia ventana', apart))
        return [*rows, ('Cambiar el nombre', lambda: self.rail.rename(name)), ('Dormir todas', lambda: ([t.doze() for t in mine if t not in self.shown], self.rail.update())),
                ('Deshacer el grupo', lambda: ([(setattr(t, 'group', ''), setattr(t, 'fixed', True)) for t in mine], self.arrange())), ('Cerrar todas', lambda: [self.close_tab(t) for t in mine])]

    def go(self, tab, beside=None):
        if tab not in self.tabs:
            return
        for t in self.shown:
            t.last = time.monotonic()
        # Tocar una de las dos que están juntas no las separa.
        shown = [tab, beside] if beside else list(self.shown) if len(self.shown) == 2 and tab in self.shown else [tab]
        self.tab, self.shown = tab, shown
        for t in shown:
            t.wake()
        for t in self.tabs:
            for w in (t.view, t.read):
                if w and not t.floating:
                    w.setVisible(t in shown and (w is t.read or not t.read))
        self.front.setVisible(any(not t.view or t.floating for t in shown))
        if self.front.isVisible():
            self.front.fill()
        if len(shown) == 2:
            for k, t in enumerate(shown):
                if t.view and not t.floating:
                    self.pile.insertWidget(k, t.view)
            self.pile.setSizes([1 if not self.pile.widget(k).isHidden() else 0 for k in range(self.pile.count())])
        self.end_find(False)
        self.next_ask()
        self.told(tab)
        self.rail.show_tab(tab)
        if tab.view and not tab.floating and not self.place.hasFocus():
            tab.view.setFocus()

    def pair(self, tab):
        if self.tab and tab is not self.tab:
            self.go(self.tab, tab)

    def beside(self, url):
        self.pair(self.new_tab(url, False, after=self.tab))

    def step(self, n):
        self.go(self.tabs[(self.tabs.index(self.tab) + n) % len(self.tabs)])

    def close_tab(self, tab):
        if tab not in self.tabs:
            return
        k = self.tabs.index(tab)
        if tab.url and not self.private and not self.web:
            self.gone = [*self.gone[-19:], (tab.url, tab.title)]
        self.waiting = [a for a in self.waiting if a[2] is not tab or a[3]()]
        self.tabs.remove(tab)
        self.rail.marks.discard(tab)
        if self.rail.held is tab:
            self.rail.held, self.rail.moving, self.rail.drop = None, False, None
        self.sort_soon()
        rest = [t for t in self.shown if t is not tab]
        self.shown = rest
        tab.end()
        if not self.tabs:
            return self.close()
        if tab is self.tab:
            self.go(rest[0] if rest else self.tabs[min(k, len(self.tabs) - 1)])
        elif not rest:
            self.go(self.tab)
        else:
            self.go(self.tab)
        return self.rail.update()

    def reopen(self):
        if self.gone:
            url, title = self.gone.pop()
            self.new_tab(url, title=title)

    def to(self, url):
        tab = self.tab
        if not url or not tab:
            return
        if url.startswith(('javascript:', 'data:')):
            return
        if tab.view:
            tab.view.setUrl(QUrl(url))
        else:
            tab.url = url
        self.go(tab)
        if tab.view:
            tab.view.setFocus()

    def told(self, tab):
        """Algo ha cambiado en una pestaña."""
        self.rail.update()
        if tab is not self.tab:
            return
        self.setWindowTitle(self.web['nombre'] if self.web else (tab.title or spoken(tab.url) or 'Página nueva') + (' - Navegador privado' if self.private else ' - Navegador'))
        if not self.place.hasFocus():
            self.place.rest()
        h = tab.view.history() if tab.view else None
        self.b_back.setEnabled(bool(h and h.canGoBack()))
        self.b_forth.setEnabled(bool(h and h.canGoForward()))
        self.b_load.setText('✕' if tab.load < 100 else '↻')
        secure = tab.url.startswith(('https:', 'file:', 'view-source:')) or not tab.url or motor.host(tab.url) in ('localhost', '127.0.0.1')
        self.place.setToolTip(tab.url if secure else 'Esta página no va cifrada: no escribas contraseñas en ella.')
        self.place.setStyleSheet('' if secure else 'border:2px solid #f5b21d;')
        saved = bool(tab.url) and motor.marked(tab.url)
        self.b_star.setChecked(saved)
        self.b_star.setText('★' if saved else '☆')
        self.b_read.setChecked(bool(tab.read))
        self.b_float.setChecked(bool(tab.floating))
        self.b_float.setVisible(bool(tab.floating) or tab.audible() or motor.topic(tab.url) == 'Vídeo' and '/watch' in tab.url)
        self.count_shield()
        for b in (self.b_star, self.b_shield, self.b_read, self.b_ask):
            b.setEnabled(bool(tab.url))

    def count_shield(self):
        free = self.tab and motor.host(self.tab.url) in self.shell.shield.free or not self.shell.shield.on
        n = self.tab.caught if self.tab else 0
        self.b_shield.setText('Sin escudo' if free else f'Escudo {n}' if n else 'Escudo')

    # ----- moverse -----
    def page(self):
        return self.tab.view.page() if self.tab and self.tab.view else None

    def back(self):
        if self.page():
            self.tab.view.back()

    def forth(self):
        if self.page():
            self.tab.view.forward()

    def reload(self, deep=False):
        page = self.page()
        if page and self.tab.load < 100:
            self.tab.view.stop()
        elif page:
            page.triggerAction(QWebEnginePage.WebAction.ReloadAndBypassCache if deep else QWebEnginePage.WebAction.Reload)

    def focus_page(self):
        (self.tab.view or self.front).setFocus()

    def zoom(self, step):
        page = self.page()
        if page:
            now = 1.0 if not step else min(4, max(.3, round(page.zoomFactor() + step, 1)))
            page.setZoomFactor(now)
            if not self.private:
                motor.set_site(motor.host(self.tab.url), zoom=now)
            self.hover(f'Tamaño {round(now * 100)} %')
            QTimer.singleShot(1200, lambda: sip.isdeleted(self) or self.hover(''))

    def star(self):
        tab = self.tab
        if tab and tab.url:
            motor.mark(tab.url, tab.title, not motor.marked(tab.url))
            self.told(tab)

    def hover(self, text):
        self.status.setText(self.status.fontMetrics().elidedText(text, Qt.TextElideMode.ElideMiddle, max(200, self.width() // 2)))
        self.status.setVisible(bool(text))
        self.status.adjustSize()
        spot = self.pile.mapTo(self, QPoint(6, self.pile.height() - self.status.height() - 6))
        self.status.move(spot)
        self.status.raise_()

    def whole(self, on, _tab=None):
        """Pantalla completa: solo la página."""
        if on == self.full:
            return
        self.full = on
        for w in (self.side, self.top):
            w.setVisible(not on)
        self.layout().setContentsMargins(*([0] * 4 if on else [10] * 4))
        (self.showFullScreen if on else self.showNormal)()
        self.fit()

    # ----- preguntas de las páginas -----
    def quiet(self, start):
        """Quita una pregunta que ya no viene a cuento."""
        self.waiting = [a for a in self.waiting if not a[0].startswith(start)]
        self.next_ask()

    def ask_bar(self, text, buttons, tab=None, no=lambda: None):
        row = (text, buttons, tab, no)
        self.waiting = [a for a in self.waiting if a[0] != text or a[3]()]
        self.waiting.insert(0, row)                      # lo último que ha pasado, delante
        self.next_ask()
        if tab is None and len(buttons) < 2:             # una noticia no se queda ahí para siempre
            QTimer.singleShot(9000, lambda: sip.isdeleted(self) or row in self.waiting and (self.waiting.remove(row), self.next_ask()))

    def next_ask(self):
        row = next((a for a in self.waiting if a[2] is None or a[2] is self.tab), None)
        self.band.setVisible(bool(row))
        while self.band_row.count():
            self.band_row.takeAt(0).widget().deleteLater()
        if not row:
            return
        self.band_text.setText(row[0])

        def answer(fn):
            if row in self.waiting:
                self.waiting.remove(row)
            fn()
            if not sip.isdeleted(self):
                self.next_ask()
        for text, fn in row[1]:
            self.band_row.addWidget(button(text, lambda f=fn: answer(f)))
        self.band_row.addWidget(button('✕', lambda: answer(row[3]), 'Cerrar'))

    # ----- buscar dentro -----
    def begin_find(self):
        if self.page():
            self.seek.show()
            self.seek_text.setFocus()
            self.seek_text.selectAll()

    def find(self, back=False):
        page = self.page()
        if page:
            flags = QWebEnginePage.FindFlag.FindBackward if back else QWebEnginePage.FindFlag(0)
            page.findText(self.seek_text.text(), flags, lambda r: sip.isdeleted(self) or self.seek_count.setText(f'{r.activeMatch()} de {r.numberOfMatches()}' if r.numberOfMatches() else 'Nada' if self.seek_text.text() else ''))

    def end_find(self, focus=True):
        if self.seek.isVisible():
            self.seek.hide()
            if self.page():
                self.page().findText('')
                if focus:
                    self.tab.view.setFocus()

    # ----- leer, preguntar, guardar -----
    def read(self):
        tab = self.tab
        if not tab or not tab.view:
            return
        if tab.read:
            tab.shut_reader()
            self.go(tab)
            return

        def got(data):
            if sip.isdeleted(self) or tab not in self.tabs or tab.read:
                return
            text = motor.readable(data)
            if not text:
                self.b_read.setChecked(False)
                return self.ask_bar('Aquí no hay un texto largo que leer aparte.', (), tab)
            box = tab.read = QTextBrowser()
            box.setOpenLinks(False)
            box.setObjectName('lector')
            box.setStyleSheet(f'#lector{{background:{"#10303f" if vitral.dark() else "#fbfaf4"};color:{ink().name()};border:0;border-radius:14px;}}')
            box.document().setDefaultStyleSheet('h1{font-size:27px;font-weight:700;} h2{font-size:20px;font-weight:700;} h3{font-size:17px;font-weight:700;} p,blockquote,pre{font-size:17px;}')
            box.setHtml(text)
            from PyQt6.QtGui import QTextBlockFormat, QTextCursor
            block, cursor = QTextBlockFormat(), QTextCursor(box.document())
            block.setLineHeight(150, 1)
            block.setBottomMargin(13)
            cursor.select(QTextCursor.SelectionType.Document)
            cursor.mergeBlockFormat(block)
            box.document().setDocumentMargin(max(28, (self.pile.width() - 720) // 2))
            box.moveCursor(QTextCursor.MoveOperation.Start)
            self.pile.insertWidget(self.pile.indexOf(tab.view), box)
            self.go(tab)
            return box.setFocus()
        tab.view.page().runJavaScript(motor.READ, 1, got)        # mundo aparte: la página no puede tocar esto

    @staticmethod
    def projects():
        import proyectos
        return proyectos.load()

    def keep_in(self, p):
        import proyectos
        ok = proyectos.add_web(p['id'], self.tab.url, self.tab.title)
        self.ask_bar(f"Guardada en «{p['nombre']}»." if ok else 'Esta página no se puede guardar.', ())

    # ---------- la IA que tienes al lado ----------
    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.ActivationChange and self.isActiveWindow():
            self.shell.last = self

    def ask_page(self, code):
        """Pregunta a la página y espera la respuesta, como mucho dos segundos y medio."""
        page = self.tab.view.page() if self.tab and self.tab.view else None
        if page is None:
            return None
        got, loop = [], QEventLoop()
        page.runJavaScript(code, 1, lambda v: (got.append(v), loop.quit()))        # mundo aparte: la página no ve ni cambia esto
        QTimer.singleShot(2500, loop.quit)
        if not got:
            loop.exec()
        return got[0] if got else None

    def on_view(self):
        if self.private:
            return {'nada': 'Es una ventana privada: no se mira.'}
        d = self.ask_page(motor.SEE)
        if not isinstance(d, dict):
            return {'nada': 'La página no ha contestado.'}
        import hilo
        return {'titulo': self.tab.title, 'sitio': hilo.clean(self.tab.url) or self.tab.url[:80], 'texto': str(d.get('texto', ''))[:60000], 'seleccion': str(d.get('sel', ''))[:20000], 'campos': [str(c)[:80] for c in d.get('campos') or []][:60]}

    def do(self, what):
        if self.private:
            return '!Es una ventana privada: no se toca.'
        op = what.get('op')
        if op == 'abrir':
            url = str(what.get('url', ''))
            if not re.match(r'https?://[^/\s@]+(/|$|\?|#)', url):
                return '!Esa dirección no vale.'
            self.shell.take([url])
            return 'Abierta en otra pestaña.'
        if op == 'rellenar':
            rows = [[str(r.get('etiqueta', ''))[:120], str(r.get('valor', ''))[:5000]] for r in what.get('campos') or [] if isinstance(r, dict)][:40]
            done = self.ask_page(motor.FILL.replace('ROWS', json.dumps(rows)))
            if not isinstance(done, list) or not any(done):
                return '!No encuentro esas casillas, o son de las que no se tocan (claves y tarjetas).'
            self.ask_bar(f'La IA ha rellenado {sum(map(bool, done))} de {len(rows)}. Repásalo: no se ha enviado nada.', ())
            return 'Rellenadas: ' + ', '.join(r[0] for r, ok in zip(rows, done) if ok) + '. Sin enviar.'
        if op == 'pulsar':
            said = self.ask_page(motor.PRESS.replace('WHAT', json.dumps(str(what.get('texto', ''))[:120])))
            return 'Pulsado: ' + str(said)[:120] if said else '!No veo nada con ese texto que se pueda pulsar.'
        return '!Aquí no se puede hacer eso.'

    def to_city(self, text):
        if not hub_call('Contar', f'{self.tab.title}\n{self.tab.url}\n\n{text}'[:18000], ''):
            self.ask_bar('Ágora no contesta ahora mismo.', ())

    def ask_city(self):
        page = self.page()
        if page and page.selectedText().strip():
            self.to_city(page.selectedText())
        elif page:
            page.runJavaScript(motor.READ, 1, lambda d: sip.isdeleted(self) or self.to_city('\n\n'.join(str(r[1]) for r in (d or {}).get('rows', []))[:16000]))

    def pdf(self):
        page = self.page()
        if page:
            name = ''.join(c if c.isalnum() or c in ' -_' else ' ' for c in self.tab.title)[:80].strip() or 'pagina'
            path = self.shell.free_name(name + '.pdf')
            page.pdfPrintingFinished.connect(lambda file, ok: sip.isdeleted(self) or self.ask_bar(f'Guardada en Descargas: {Path(file).name}' if ok else 'No se ha podido guardar en PDF.', (('Enseñar', lambda: show_file(file)),) if ok else ()), Qt.ConnectionType.SingleShotConnection)
            page.printToPdf(str(path))

    def inside(self):
        page = self.page()
        if page and not page.devToolsPage():
            box = QWebEngineView()
            box.setWindowTitle('Por dentro - ' + self.tab.title)
            box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            tools = QWebEnginePage(self.profile, box)
            box.setPage(tools)
            page.setDevToolsPage(tools)
            box.resize(900, 560)
            box.show()

    # ----- menús -----
    def shield_menu(self):
        name, shield, menu = motor.host(self.tab.url), self.shell.shield, QMenu(self)
        menu.addAction(f'{self.tab.caught} rastreadores y anuncios parados aquí' if self.tab.caught else 'Aquí no he tenido que parar nada').setEnabled(False)

        def site():
            free = name not in shield.free
            (shield.free.add if free else shield.free.discard)(name)
            if not self.private:
                motor.set_site(name, shield=not free)
            self.reload()
        act = menu.addAction(f'Proteger en {name}', site)
        act.setCheckable(True)
        act.setChecked(name not in shield.free)
        act.setEnabled(shield.on)
        whole = menu.addAction('Escudo en todas las webs', lambda: (setattr(shield, 'on', not shield.on), motor.configure(escudo=shield.on), self.reload()))
        whole.setCheckable(True)
        whole.setChecked(shield.on)
        menu.addSeparator()
        days = escudo.old()
        menu.addAction('Poner listas de anuncios…' if days is None else f'Poner al día las listas ({escudo.rules.count:,} reglas)'.replace(',', '.'), self.lists)
        menu.addAction('Extensiones…', lambda: Extensiones(self))
        menu.exec(self.b_shield.mapToGlobal(QPoint(0, self.b_shield.height() + 4)))

    def lists(self):
        """Se bajan porque lo pides tú: tres archivos de texto, de sus autores."""
        def go():
            self.ask_bar('Bajando las listas…', ())
            self.shell.fetch_lists(lambda n: sip.isdeleted(self) or (self.quiet('Bajando'), self.ask_bar(f'Listas puestas: {escudo.rules.count:,} reglas.'.replace(',', '.') if n else 'No se han podido bajar. Prueba más tarde.', ())))
        self.ask_bar('¿Bajo EasyList, EasyPrivacy y EasyList en español? Son unos 5 MB de texto de easylist.to y adblockplus.org. Después se ponen al día cada semana.', (('Bajarlas', go),))

    def more(self):
        menu, s = QMenu(self), motor.settings()
        if self.web:
            for text, fn in (('Ir al principio', lambda: self.to(self.web['url'])), ('Abrir en el navegador', lambda: self.shell.main().new_tab(self.tab.url)), ('Buscar en la página', self.begin_find), ('Más grande', lambda: self.zoom(.1)), ('Más pequeña', lambda: self.zoom(-.1)), ('Vídeo flotante', lambda: extra.float_video(self, self.tab)), ('Quitar esta aplicación…', self.unweb)):
                menu.addAction(text, fn)
            return menu.exec(self.b_more.mapToGlobal(QPoint(self.b_more.width() - menu.sizeHint().width(), self.b_more.height() + 4)))
        web = self.tab.url.startswith(('http://', 'https://'))
        for row in (('Página nueva', self.new_tab), ('Ventana nueva', lambda: self.shell.open([])), ('Ventana privada', lambda: self.shell.open([], True)), None, ('Historial', self.history), ('Descargas', self.show_down_list), ('Buscar en la página', self.begin_find), ('Guardar en PDF', self.pdf), None,
                         ('Más grande', lambda: self.zoom(.1)), ('Más pequeña', lambda: self.zoom(-.1)), ('Pantalla completa', lambda: self.whole(True)), None):
            menu.addAction(*row) if row else menu.addSeparator()
        menu.addAction('Vídeo flotante', lambda: extra.float_video(self, self.tab)).setEnabled(web)
        menu.addAction('Preguntar a varias pestañas…', lambda: extra.Varias(self)).setEnabled(any(t.url for t in self.tabs))
        if not self.private:
            save = menu.addMenu('Guardar en un proyecto')
            save.setEnabled(web)
            for p in self.projects():
                save.addAction(p['nombre'], lambda p=p: self.keep_in(p))
            if save.isEmpty():
                save.addAction('Levanta antes uno en la ciudad: Ágora, Tus proyectos').setEnabled(False)
            menu.addAction('Vigilar webs…', lambda: extra.Vigilancias(self))
            menu.addAction('Convertir en aplicación…', lambda: extra.Convertir(self)).setEnabled(web)
            menu.addAction('Extensiones…', lambda: Extensiones(self))
            menu.addSeparator()
            saved = motor.marks()
            sub = menu.addMenu('Marcadores')
            sub.setEnabled(bool(saved))
            for url, name in saved[:60]:
                sub.addAction((name or motor.host(url))[:52].replace('&', '&&'), lambda u=url: self.new_tab(u)).setToolTip(url)
            sub = menu.addMenu('Buscar con')
            for key, (name, _u) in motor.SEARCH.items():
                act = sub.addAction(name, lambda k=key: motor.configure(buscador=k))
                act.setCheckable(True)
                act.setChecked(s['buscador'] == key)
            sub = menu.addMenu('Dormir pestañas')
            for n, text in ((5, 'A los 5 minutos'), (20, 'A los 20 minutos'), (60, 'A la hora'), (0, 'Nunca')):
                act = sub.addAction(text, lambda n=n: motor.configure(dormir=n))
                act.setCheckable(True)
                act.setChecked(s['dormir'] == n)
            self.how_menu(menu.addMenu('Agrupar las pestañas'))
            for key, text in (('recordar', 'Recordar por dónde paso'), ('volver', 'Al abrir, volver a lo que tenía')):
                act = menu.addAction(text, lambda k=key: (motor.configure(**{k: not s[k]}), self.sort_soon()))
                act.setCheckable(True)
                act.setChecked(s[key])
            menu.addAction('Traer marcadores e historial de Chrome', self.bring)
            menu.addAction('Borrar rastro…', self.wipe)
        menu.addSeparator()
        menu.addAction('Abrir esta página en Chrome', self.in_chrome).setEnabled(bool(self.tab.url) and not self.private)
        menu.exec(self.b_more.mapToGlobal(QPoint(self.b_more.width() - menu.sizeHint().width(), self.b_more.height() + 4)))

    def in_chrome(self, tab=None):
        self.chrome_at((tab or self.tab).url)

    @staticmethod
    def chrome_at(url):
        from archivos import run
        if url.startswith(('http://', 'https://')):
            run(['google-chrome-stable', url])

    def unweb(self):
        def go():
            extra.drop_web(self.web['id'])
            hub_call('Desanclar', self.web['id'])
            self.close()
        self.ask_bar(f'¿Quito {self.web["nombre"]} de las aplicaciones? Tu cuenta en la web no se toca.', (('Quitarla', go),))

    def bring(self):
        n, m = motor.bring_marks(motor.chrome_marks()), motor.bring_past(motor.chrome_past())
        self.ask_bar(f'Traído de Chrome: {n} marcadores y {m} webs del historial.' if n or m else 'No hay nada nuevo en Chrome.', ())
        self.front.fill()

    def wipe(self):
        def gone(since):
            motor.forget(since=since)
            self.shell.profile.clearHttpCache()
            self.front.fill()
            self.ask_bar('Borrado. Tus páginas guardadas y tus sesiones siguen.', ())

        def out():
            self.shell.profile.cookieStore().deleteAllCookies()
            self.ask_bar('Sesiones cerradas en todas las webs.', ())
        self.ask_bar('¿Qué borro?', (('La última hora', lambda: gone(time.time() - 3600)), ('Todo el historial', lambda: gone(0)), ('Cerrar sesión en todas las webs', out)))

    def history(self):
        Historial(self)

    def show_down_list(self):
        self.downs.flip()

    # ----- ventana -----
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        night, w, h = vitral.dark(), self.width(), self.height()
        p.fillRect(self.rect(), QColor(('#1d1836' if self.private else '#10303f') if night else '#e9e4f4' if self.private else '#eef5f2'))
        hues = [] if self.private else vitral_tono.shared().rows      # los colores de lo que suena, si suena algo
        vitral_tono.backdrop(p, self.rect(), hues, night)
        lead, points = QPen(QColor(255, 255, 255, 18 if night else 150), 1), [QPointF(0, h), QPointF(0, h * .5), QPointF(130, h * .72), QPointF(90, h), QPointF(260, h * .9), QPointF(0, 0), QPointF(w * .4, 0), QPointF(w * .2, 70), QPointF(0, h * .22), QPointF(w, 0), QPointF(w * .72, 0), QPointF(w * .86, 60), QPointF(w, h * .16)]
        p.setPen(lead)
        for k, tri in enumerate(((0, 1, 2), (0, 2, 3), (3, 2, 4), (5, 6, 7), (5, 7, 8), (10, 9, 11), (9, 12, 11))):
            c = QColor(('#9b6be0', '#5a8df0')[k % 2] if self.private else hues[k % 4][0] if hues else TINTS[k % 5])
            c.setAlpha(46 if night else 48)
            p.setBrush(c)
            p.drawPolygon(QPolygonF([points[i] for i in tri]))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit()

    def fit(self):
        w = self.width()
        if self.web:
            self.side.hide()
            for b in (self.b_ask, self.b_read, self.b_star, self.b_shield, self.b_forth):
                b.hide()
            return
        if self.roomy != (w >= 860):                     # al pasar de grande a pequeña, o al revés, vuelve a mandar el tamaño
            self.roomy, self.slim = w >= 860, None
        slim = self.slim if self.slim is not None else w < 860 or motor.settings()['estrecha']
        self.side.setFixedWidth(52 if slim else 206)
        self.b_new.setText('+' if slim else '+  Página nueva')
        self.b_side.setText('☰' if slim else '☰  Pestañas')
        for b, need in ((self.b_ask, 760), (self.b_read, 640), (self.b_shield, 560), (self.b_forth, 500)):
            b.setVisible(w >= need)
        self.place.list.hide()
        if self.downs.isVisible():
            self.downs.put()

    def closeEvent(self, event):
        busy = [d for d in self.shell.downs if not d.isFinished()] if len(self.shell.windows) == 1 else []
        self.sorter.stop()
        if busy and not getattr(self, 'sure', False):
            event.ignore()
            self.ask_bar(f'Hay {len(busy)} descargas a medias.', (('Cerrar y dejarlas', lambda: (setattr(self, 'sure', True), self.close())),))
            return
        for a in self.waiting:
            a[3]()
        self.waiting = []
        mine = [s for s in (self.shell.told(self),) if s]
        if mine:
            hub_call('Rota', APP, json.dumps(mine[0]))
        self.shell.closing(self)
        for t in self.tabs:
            t.end()
        super().closeEvent(event)


# ---------- descargas ----------
def show_file(path):
    bus = QDBusInterface('org.freedesktop.FileManager1', '/org/freedesktop/FileManager1', 'org.freedesktop.FileManager1', QDBusConnection.sessionBus())
    rows = QDBusArgument()
    rows.add([QUrl.fromLocalFile(str(path)).toString()], QMetaType.Type.QStringList.value)      # una lista a secas llega como «av» y Archivos la rechaza
    bus.asyncCall('ShowItems', rows, '')


class Descargas(QFrame):
    def __init__(self, window):
        super().__init__(window)
        self.window_, self.bars = window, {}
        self.setObjectName('opaco')
        self.col = QVBoxLayout(self)
        self.col.setContentsMargins(14, 12, 14, 12)
        self.col.setSpacing(8)
        self.hide()

    def flip(self):
        if self.isVisible():
            return self.hide()
        return self.fill()

    def fill(self):
        self.bars = {}
        while self.col.count():
            w = self.col.takeAt(0).widget()
            if w:
                w.deleteLater()
        rows = [d for d in self.window_.shell.downs if not sip.isdeleted(d)][-6:][::-1]
        head = label('Descargas' if rows else 'No hay descargas en esta sesión.', 'title' if rows else 'muted')
        self.col.addWidget(head)
        head.show()                                      # si no, el panel ya abierto no cuenta con ello
        for d in rows:
            box = QWidget()
            line = QHBoxLayout(box)
            line.setContentsMargins(0, 0, 0, 0)
            name = label(self.fontMetrics().elidedText(d.downloadFileName(), Qt.TextElideMode.ElideMiddle, 210))
            name.setToolTip(d.downloadFileName())
            line.addWidget(name, 1)
            path = str(Path(d.downloadDirectory()) / d.downloadFileName())
            if d.state() == QWebEngineDownloadRequest.DownloadState.DownloadCompleted:
                line.addWidget(button('Enseñar', lambda p=path: show_file(p)))
            elif d.isFinished():
                line.addWidget(label('Cancelada' if d.state() == QWebEngineDownloadRequest.DownloadState.DownloadCancelled else 'Ha fallado', 'muted'))
            else:
                bar = QProgressBar()
                bar.setFixedWidth(90)
                bar.setTextVisible(False)
                self.bars[d] = bar
                line.addWidget(bar)
                line.addWidget(button('Parar', d.cancel))
            self.col.addWidget(box)
            box.show()
        self.beat()
        self.put()

    def beat(self):
        for d, bar in self.bars.items():
            if not sip.isdeleted(d) and not sip.isdeleted(bar):
                bar.setRange(0, 1000 if d.totalBytes() > 0 else 0)
                bar.setValue(round(1000 * d.receivedBytes() / d.totalBytes()) if d.totalBytes() > 0 else 0)

    def put(self):
        self.setFixedWidth(min(390, self.window_.width() - 30))
        self.layout().invalidate()
        self.layout().activate()
        self.resize(self.width(), self.layout().sizeHint().height())
        self.move(self.window_.width() - self.width() - 14, 58)
        self.show()
        self.raise_()


class Historial(QFrame):
    """Por dónde has pasado, con buscador. Cada fila se puede olvidar."""

    def __init__(self, window):
        super().__init__(window)
        self.window_ = window
        self.setObjectName('opaco')
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        col = QVBoxLayout(self)
        col.setContentsMargins(20, 16, 20, 16)
        top = QHBoxLayout()
        self.find = QLineEdit()
        self.find.setPlaceholderText('Buscar en tu historial')
        self.find.textChanged.connect(self.fill)
        top.addWidget(self.find, 1)
        top.addWidget(button('Olvidar lo elegido', self.forget))
        top.addWidget(button('✕', self.close, 'Cerrar'))
        col.addLayout(top)
        self.list = QListWidget()
        self.list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.list.itemActivated.connect(lambda i: (window.new_tab(i.data(Qt.ItemDataRole.UserRole)), self.close()))
        col.addWidget(self.list, 1)
        self.setGeometry(window.rect().adjusted(40, 40, -40, -40))
        self.fill('')
        self.show()
        self.raise_()
        self.find.setFocus()

    def fill(self, text):
        from archivos_piezas import moment
        self.list.clear()
        for url, title, at in motor.past(text):
            item = QListWidgetItem(f'{moment(at)}   {title or spoken(url)}   {spoken(url)}')
            item.setData(Qt.ItemDataRole.UserRole, url)
            item.setToolTip(url)
            self.list.addItem(item)

    def forget(self):
        for item in self.list.selectedItems():
            motor.forget(item.data(Qt.ItemDataRole.UserRole))
        self.fill(self.find.text())

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        elif event.key() == Qt.Key.Key_Delete:
            self.forget()


class Extensiones(extra.Panel):
    """Las de Chrome que valen en este motor. Se meten desde un archivo tuyo."""

    def __init__(self, window):
        super().__init__(window, 'Extensiones')
        self.manager = window.shell.profile.extensionManager()
        self.list = QListWidget()
        self.list.setWordWrap(True)
        self.list.currentItemChanged.connect(lambda *_: self.tell())
        self.col.addWidget(self.list, 1)
        self.fact = label('Bloquear anuncios ya lo hace el escudo. Aquí van las demás: modo oscuro, saltar patrocinios, contraseñas…', 'muted', True)
        self.col.addWidget(self.fact)
        row = QHBoxLayout()
        row.addWidget(button('Añadir archivo…', self.add, 'Un .crx o un .zip', 'primary'))
        row.addWidget(button('Añadir carpeta…', lambda: self.add(True)))
        row.addStretch()
        self.b_show, self.b_on, self.b_drop = button('Abrir', self.popup), button('Apagar', self.flip), button('Quitar', self.drop)
        for b in (self.b_show, self.b_on, self.b_drop):
            row.addWidget(b)
        self.col.addLayout(row)
        self.fill()
        self.open()

    def fill(self):
        self.list.clear()
        for path, row in extra_rows().items():
            item = QListWidgetItem(f'{row["nombre"]} {row["version"]}' + ('' if row['on'] else ', apagada') + (f'\nPuede {", ".join(row["puede"])}.' if row['puede'] else ''))
            item.setData(Qt.ItemDataRole.UserRole, path)
            self.list.addItem(item)
        self.list.setCurrentRow(0)
        self.tell()

    def now(self):
        item = self.list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def info(self):
        return next((e for e in self.manager.extensions() if self.now() and Path(e.path()).resolve() == Path(self.now()).resolve()), None)

    def tell(self):
        path, e = self.now(), self.info()
        for b in (self.b_on, self.b_drop):
            b.setEnabled(bool(path))
        self.b_show.setEnabled(bool(e and e.isEnabled() and not e.actionPopupUrl().isEmpty()))
        if path:
            self.b_on.setText('Apagar' if extra_rows()[path]['on'] else 'Encender')

    def add(self, folder=False):
        from PyQt6.QtWidgets import QFileDialog
        start = str(Programa.folder())
        path = QFileDialog.getExistingDirectory(self, 'La carpeta de la extensión', start) if folder else QFileDialog.getOpenFileName(self, 'La extensión', start, 'Extensiones (*.crx *.zip)')[0]
        if path:
            self.put(path)

    def put(self, path):
        from archivos import ask
        if not self.window_.shell.linked:
            return self.fact.setText('Este perfil no admite extensiones.')
        try:
            box, card = escudo.unpack(path)
        except ValueError as error:
            return self.fact.setText(str(error))
        name, can = ext_name(box, card), escudo.wants(card)
        if ask(self.window_, f'¿Añadir {name}?', 'Podrá ' + ', '.join(can) + '. Ponla solo si te fías de quien la hace.' if can else 'No pide permisos especiales.', (('no', 'No', 'mini'), ('si', 'Añadir', 'primary'))) != 'si':
            escudo.drop(box)
            return None
        rows = extra_rows()
        rows[str(box)] = {'nombre': name, 'version': str(card.get('version', ''))[:20], 'puede': can, 'on': True}
        extra_write(rows)
        self.manager.loadExtension(str(box))
        self.fill()
        return self.fact.setText('Añadida. Vuelve a cargar las páginas para que haga efecto.')

    def flip(self):
        path, rows, e = self.now(), extra_rows(), self.info()
        rows[path]['on'] = not rows[path]['on']
        extra_write(rows)
        if e:
            self.manager.setExtensionEnabled(e, rows[path]['on'])
        elif rows[path]['on']:
            self.manager.loadExtension(path)
        self.fill()

    def drop(self):
        path, rows, e = self.now(), extra_rows(), self.info()
        rows.pop(path, None)
        extra_write(rows)
        if e:
            self.manager.unloadExtension(e)
        escudo.drop(path)
        self.fill()

    def popup(self):
        e = self.info()
        if e:
            box = QWebEngineView()
            box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            box.setWindowTitle(e.name())
            box.setPage(QWebEnginePage(self.window_.profile, box))
            box.resize(400, 560)
            box.setUrl(e.actionPopupUrl())
            box.show()
            self.window_.shell.popups.append(box)
            box.destroyed.connect(lambda: self.window_.shell.popups.clear())


EXTS = HOME / '.config/nimbo/extensiones.json'


def extra_rows():
    with contextlib.suppress(OSError, ValueError, AttributeError):
        return {k: v for k, v in json.loads(EXTS.read_text()).items() if Path(k, 'manifest.json').is_file() and escudo.EXT in Path(k).parents}
    return {}


def extra_write(rows):
    from nimbo_permisos import _atomic
    _atomic(EXTS, rows)


def ext_name(box, card):
    """Muchas guardan su nombre en otro archivo, por idiomas."""
    name = str(card.get('name', 'Extensión'))
    m = re.fullmatch(r'__MSG_(\w+)__', name)
    if m:
        for lang in ('es', str(card.get('default_locale', 'en')), 'en'):
            with contextlib.suppress(OSError, ValueError, KeyError, TypeError, AttributeError):
                rows = json.loads((Path(box) / '_locales' / Path(lang).name / 'messages.json').read_text('utf-8-sig'))
                return str(next(v for k, v in rows.items() if k.lower() == m[1].lower())['message'])[:60]
    return name[:60]


# ---------- el programa ----------
@pyqtClassInfo('D-Bus Interface', APP)
class Mando(QObject):
    def __init__(self, shell):
        super().__init__()
        self.shell = shell

    @pyqtSlot('QStringList')
    def Abrir(self, urls):
        self.shell.take([motor.where(u) for u in urls][:12])

    @pyqtSlot('QStringList')
    def Privada(self, urls):
        self.shell.open([motor.where(u) for u in urls][:12], True)

    @pyqtSlot(str)
    def Web(self, ident):
        self.shell.web(ident)

    @pyqtSlot(str, result=str)
    def Mirar(self, title):
        w = self.shell.facing(title)
        return json.dumps(w.on_view() if w else {})

    @pyqtSlot(str, result=str)
    def Hacer(self, text):
        try:
            what = json.loads(text)
            w = self.shell.facing(str(what.get('titulo', '')))
            return w.do(what) if w else '!Ya no hay ninguna ventana.'
        except (ValueError, TypeError, AttributeError, KeyError):
            return '!No he entendido eso.'

    @pyqtSlot(result=str)
    def Estado(self):
        """Lo que hay abierto, para las mesas. De las ventanas privadas no se dice nada."""
        return json.dumps(self.shell.state())

    @pyqtSlot(str)
    def Montar(self, text):
        with contextlib.suppress(ValueError, TypeError, AttributeError):
            self.shell.restore(json.loads(text))


class Programa(QObject):
    def __init__(self, app):
        super().__init__()
        self.app, self.windows, self.downs, self.secret, self.lights, self.popups = app, [], [], None, {}, []
        self.home = HOME / '.local/share/nimbo-navegador/perfil'
        self.linked = self.link()
        self.profile = QWebEngineProfile('agora', self)
        if not self.linked or Path(self.profile.persistentStoragePath()).resolve() != self.home.resolve():
            self.linked = False
            self.profile.setPersistentStoragePath(str(self.home))
        self.profile.setCachePath(str(HOME / '.cache/nimbo-navegador'))
        self.profile.setHttpCacheMaximumSize(250 << 20)
        self.shield = Escudo(self)
        with motor.base() as db:
            self.shield.free = {r[0] for r in db.execute('SELECT host FROM sitios WHERE escudo=0')}
        self.shield.caught.connect(self.caught)
        self.prepare(self.profile)
        self.present = extra.present(self)
        self.profile.setNotificationPresenter(self.present)
        self.profile.extensionManager().loadFinished.connect(self.extended)
        self.load_extensions()
        self.vigia, self.fetching = extra.Vigia(self), False
        escudo.load()
        self.clock = QTimer(self, interval=30000)
        self.clock.timeout.connect(self.beat)
        self.clock.start()
        self.hour, self.saved = vitral.hour(), ''
        bus = QDBusConnection.sessionBus()
        self.door = Mando(self)
        bus.registerObject('/Navegador', self.door, QDBusConnection.RegisterOption.ExportAllSlots)
        bus.registerService(APP)
        QTimer.singleShot(5000, motor.tidy)

    def prepare(self, profile):
        profile.setHttpUserAgent(' '.join(x for x in profile.httpUserAgent().split() if not x.startswith('QtWebEngine/')))
        profile.setHttpAcceptLanguage('es-ES,es;q=0.9,en;q=0.7')
        profile.setUrlRequestInterceptor(self.shield)
        profile.downloadRequested.connect(self.download)
        s, A = profile.settings(), QWebEngineSettings.WebAttribute
        for a, on in ((A.FullScreenSupportEnabled, True), (A.PdfViewerEnabled, True), (A.PluginsEnabled, True), (A.ScrollAnimatorEnabled, True), (A.ScreenCaptureEnabled, True), (A.WebRTCPublicInterfacesOnly, True), (A.DnsPrefetchEnabled, False), (A.HyperlinkAuditingEnabled, False),
                      (A.JavascriptCanPaste, False), (A.BackForwardCacheEnabled, False), (A.LocalContentCanAccessRemoteUrls, False)):
            s.setAttribute(a, on)

    def hidden(self):
        if self.secret is None:
            self.secret = QWebEngineProfile(self)        # sin nombre: todo en memoria
            self.prepare(self.secret)
        return self.secret

    def caught(self, first):
        for w in self.windows:
            for t in w.tabs:
                if QUrl(t.url).host() == first and t.view:
                    t.caught += 1
            w.count_shield()

    def open(self, urls, private=False):
        w = Ventana(self, private)
        self.windows.append(w)
        w.show()
        for u in urls or ['']:
            w.new_tab(u)
        w.activateWindow()
        return w

    def link(self):
        """Cambiar la carpeta del perfil una vez creado rompe las extensiones en Qt: se entra por la de siempre, que lleva a la nuestra."""
        spot = HOME / '.local/share/Navegador/QtWebEngine/agora'
        try:
            self.home.mkdir(parents=True, exist_ok=True, mode=0o700)
            spot.parent.mkdir(parents=True, exist_ok=True)
            if spot.is_symlink() or not spot.exists():
                if not spot.is_symlink() or spot.resolve() != self.home.resolve():
                    spot.unlink(missing_ok=True)
                    spot.symlink_to(self.home)
            elif any(spot.iterdir()):
                return False
            else:
                spot.rmdir()
                spot.symlink_to(self.home)
            return True
        except OSError:
            return False

    def extended(self, e):
        """El motor las carga apagadas, y encenderlas dentro de su propio aviso lo tumba: un momento después."""
        path = str(e.path())
        QTimer.singleShot(150, lambda: self.light(path))

    def light(self, path):
        manager = self.profile.extensionManager()
        row = next((r for k, r in extra_rows().items() if Path(k).resolve() == Path(path).resolve()), None)
        for e in manager.extensions():
            if row and row['on'] and Path(e.path()).resolve() == Path(path).resolve() and e.isLoaded() and not e.isEnabled():
                manager.setExtensionEnabled(e, True)

    def load_extensions(self):
        """Si la última vez se cayó mientras las encendía, hoy arranca sin ellas."""
        rows = extra_rows()
        if not rows or not self.linked:
            return
        if any(r.get('probando') for r in rows.values()):
            for r in rows.values():
                r['on'] = r['on'] and not r.get('probando')
        for r in rows.values():
            r['probando'] = r['on']
        extra_write(rows)
        for path, r in rows.items():
            if r['on']:
                self.profile.extensionManager().loadExtension(path)
        QTimer.singleShot(6000, self.loaded_well)

    def loaded_well(self):
        extra_write({k: {**r, 'probando': False} for k, r in extra_rows().items()})

    def normal(self):
        return [w for w in self.windows if not w.private and not w.web]

    def main(self):
        """La ventana de siempre, abierta si hace falta."""
        rows = self.normal()
        if not rows and not (motor.settings()['volver'] and self.restore(motor.session())):
            self.open([])
        return self.normal()[-1]

    def web(self, ident):
        """Una web que es una aplicación: su ventana, su icono, tus mismas sesiones."""
        w = next((w for w in self.windows if w.web and w.web['id'] == ident), None)
        row = extra.webs().get(ident)
        if w or not row:
            return self.front(w) if w else self.main().ask_bar('Esa aplicación ya no está.', ())
        old = self.app.desktopFileName()
        self.app.setDesktopFileName(ident)               # Wayland lo mira al nacer la ventana
        w = Ventana(self, web={'id': ident, **row})
        w.setWindowTitle(row['nombre'])
        self.windows.append(w)
        w.new_tab(row['url'])                            # antes de enseñarla: con la primera página Qt rehace la ventana, y nacería otra vez con el nombre del Navegador
        w.show()
        self.app.processEvents()
        self.app.setDesktopFileName(old)
        return w.activateWindow()

    @staticmethod
    def front(w):
        """Delante, también si está minimizada: en Wayland una ventana no sabe que lo está, pero Ágora sí."""
        w.activateWindow()
        hub_call('Enfrente', w.web['id'] if w.web else APP, w.windowTitle())

    def show_host(self, name):
        for w in self.windows:
            for t in w.tabs:
                if motor.host(t.url) == name:
                    w.go(t)
                    return self.front(w)
        return None

    def fetch_lists(self, done=lambda n: None):
        if self.fetching:
            return
        self.fetching = True
        from archivos_piezas import behind

        def got(n):
            self.fetching = False
            done(n if isinstance(n, int) else 0)

        def work():
            n = escudo.fetch()
            escudo.load().join()
            return n
        behind(self, work, got, 'listas', 1)

    def take(self, urls):
        """Un enlace de otro programa: pestaña nueva en la ventana de siempre."""
        if not self.normal():
            self.main()
            if not urls:
                return self.normal()[-1].activateWindow()
        w = next(iter(reversed(self.normal())), None)
        if not w or not urls:
            return self.open(urls)
        for u in urls:
            blank = w.tab and not w.tab.url
            w.to(u) if blank else w.new_tab(u)
        return w.activateWindow()

    @staticmethod
    def told(w):
        tabs = [t for t in w.tabs if t.url]
        if w.private or w.web or not tabs:
            return None
        return {'titulo': w.windowTitle(), 'tabs': [{'url': t.url, 'title': t.title, **({'group': t.group, 'fixed': True} if t.fixed else {})} for t in tabs], 'at': tabs.index(w.tab) if w.tab in tabs else 0, 'pair': len(w.shown) == 2,
                'grupos': {g: [w.hue(g), g in w.rail.shut] for g in w.groups()}}

    def facing(self, title=''):
        """La ventana de la que se habla: por su título o, si no, la última que se tocó."""
        named = [w for w in self.windows if title and w.tab and w.tab.title and w.tab.title in title]
        rows, last = named or self.windows, getattr(self, 'last', None)
        return last if last in rows else rows[-1] if rows else None

    def state(self):
        return [s for w in self.windows if (s := self.told(w))]

    def restore(self, rows):
        for row in rows[:8]:
            tabs = [t for t in row.get('tabs', []) if motor.where(str(t.get('url', ''))) == t.get('url')][:60]
            if not tabs:
                continue
            w = Ventana(self)
            self.windows.append(w)
            w.show()
            for t in tabs:
                tab = Pestana(w, t['url'], str(t.get('title', '')))
                tab.group, tab.fixed = str(t.get('group', ''))[:30], bool(t.get('fixed'))
                w.tabs.append(tab)                       # dormidas hasta que las toques
            for g, look in (row.get('grupos') if isinstance(row.get('grupos'), dict) else {}).items():
                if isinstance(look, list) and len(look) == 2 and re.fullmatch('#[0-9a-f]{6}', str(look[0])):
                    w.colors[g] = look[0]
                    w.rail.shut |= {g} if look[1] is True else set()
            at = row.get('at', 0)
            w.go(w.tabs[at if isinstance(at, int) and 0 <= at < len(w.tabs) else 0])
            w.sort()
        return bool(self.windows)

    def save(self):
        now = self.state()
        text = json.dumps(now)
        if text != self.saved:
            self.saved = text
            motor.session(now)

    def beat(self):
        after = motor.settings()['dormir'] * 60
        for w in self.windows:
            for t in w.tabs:
                if after and t not in w.shown and time.monotonic() - t.last > after and t.doze():
                    w.rail.update()
        if self.normal():
            self.save()
        if vigila.due():
            self.vigia.run()
        if (escudo.old() or 0) > 7 and time.monotonic() - getattr(self, 'tried', -9e9) > 6 * 3600:
            self.tried = time.monotonic()
            self.fetch_lists()
        if vitral.hour() != self.hour:
            self.hour = vitral.hour()
            vitral.paint(self.app)
            for w in self.windows:
                w.setStyleSheet(vitral.sheet())
                w.update()

    def closing(self, window):
        if self.normal() == [window]:
            self.save()                                  # la última: lo suyo vuelve al abrir
        self.windows.remove(window)
        window.deleteLater()
        if self.secret and not any(w.private for w in self.windows):
            old, self.secret = self.secret, None
            QTimer.singleShot(1500, old.deleteLater)
        if not self.windows:
            QTimer.singleShot(400, lambda: self.windows or self.vigia.row or self.app.quit())

    # ----- descargas -----
    @staticmethod
    def folder():
        from archivos_piezas import own_places
        return Path(next((p for n, p, _c in own_places() if n == 'Descargas'), str(HOME)))

    def free_name(self, name):
        path = self.folder() / name
        stem, k = path.with_suffix('') if path.suffix else path, 2
        while path.exists() or Path(str(path) + '.download').exists():
            path = Path(f'{stem} ({k}){path.suffix}')
            k += 1
        return path

    @staticmethod
    def remember(path, title, link):
        import hilo
        try:
            hilo.note(path, 'web', title, hilo.clean(link))
        except Exception as error:                       # apuntarlo no puede estropear la descarga
            print('hilo:', type(error).__name__, file=sys.stderr, flush=True)

    def download(self, d):
        name = Path(d.suggestedFileName() or 'descarga').name.lstrip('.') or 'descarga'
        path = self.free_name(name[-180:])
        d.setDownloadDirectory(str(path.parent))
        d.setDownloadFileName(path.name)
        d.accept()
        self.downs.append(d)
        self.follow_down(d, path)
        page = d.page()
        if not self.secret or page is None or page.profile() is not self.secret:
            title, link = (page.title(), page.url().toString()) if page else ('', '')
            link = link if link.startswith('http') else d.url().toString()
            d.stateChanged.connect(lambda s, p=path: s == QWebEngineDownloadRequest.DownloadState.DownloadCompleted and self.remember(p, title, link))
        w = page.tab.window_ if isinstance(page, Pagina) and not sip.isdeleted(page.tab.window_) else next(iter(self.windows), None)
        for x in self.windows:
            d.receivedBytesChanged.connect(x.downs.beat)
            d.stateChanged.connect(lambda _s, x=x: sip.isdeleted(x) or x.downs.isVisible() and x.downs.fill())
        if w:
            w.downs.fill()
            if page and isinstance(page, Pagina) and page.tab in w.tabs and not page.tab.url and len(w.tabs) > 1:
                w.close_tab(page.tab)                    # la pestaña que solo venía a bajar algo

    def follow_down(self, d, path):
        """La descarga, también en la isla y en el icono de la barra. En una ventana privada no se dice qué es."""
        from actividad import Actividad
        States, began = QWebEngineDownloadRequest.DownloadState, time.monotonic()
        page = d.page()
        hidden = bool(self.secret and page is not None and page.profile() is self.secret)
        live = Actividad('org.nimbo.Navegador', 'Bajando', para=lambda: sip.isdeleted(d) or d.cancel(), parent=self, detalle='' if hidden else path.name, sitio='' if hidden else str(path))

        def step():
            spent = time.monotonic() - began
            live.va(total=max(0, d.totalBytes()), hecho=d.receivedBytes(), prisa=int(d.receivedBytes() / spent) if spent > 1 else 0)

        def turn(state):
            if state == States.DownloadCompleted:
                live.acaba(True)
            elif state in (States.DownloadCancelled, States.DownloadInterrupted):
                live.acaba(False, 'Se ha cortado. Vuelve a intentarlo.' if state == States.DownloadInterrupted else None)
        d.receivedBytesChanged.connect(step)
        d.stateChanged.connect(turn)


def main():
    args = [a for k, a in enumerate(sys.argv) if k and not a.startswith('--') and sys.argv[k - 1] != '--montar']
    urls = [motor.where(a) for a in args]
    private = '--privada' in sys.argv
    web, looking = next((a[6:] for a in sys.argv if a.startswith('--web=')), ''), '--vigila' in sys.argv
    if looking and not vigila.due():
        return 0
    bus = QDBusConnection.sessionBus()
    mount = sys.argv[sys.argv.index('--montar') + 1] if '--montar' in sys.argv[:-1] else ''
    if bus.interface().isServiceRegistered(APP).value():
        if looking:
            return 0                                     # el que está abierto ya las mira
        if web:
            QDBusInterface(APP, '/Navegador', APP, bus).call('Web', web)
            return 0
        if mount:
            QDBusInterface(APP, '/Navegador', APP, bus).call('Montar', mount)
            return 0
        many = QDBusArgument()
        many.add(urls, QMetaType.Type.QStringList.value)     # vacía a secas no lleva tipo y no la reconocen
        QDBusInterface(APP, '/Navegador', APP, bus).call('Privada' if private else 'Abrir', many)
        return 0
    os.umask(0o077)
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    app = QApplication(['navegador'])
    app.setApplicationName('Navegador')
    app.setDesktopFileName(APP)
    app.setQuitOnLastWindowClosed(False)
    QIcon.setThemeSearchPaths([str(HOME / '.local/share/icons'), '/usr/share/icons'])
    QIcon.setThemeName('ÁgoraGlass')
    app.setWindowIcon(ciudad.icon('navegador'))
    vitral.install(app)
    shell = app.shell = Programa(app)
    if looking:
        shell.vigia.run(None, lambda: shell.windows or app.quit())
    elif web:
        shell.web(web)
    elif mount:
        shell.door.Montar(mount)
        shell.windows or shell.open([])
    elif private:
        shell.open(urls, True)
    elif not (motor.settings()['volver'] and shell.restore(motor.session())):
        shell.open(urls)
    elif urls:
        shell.take(urls)
    code = app.exec()
    shell.profile.deleteLater()
    return code


if __name__ == '__main__':
    sys.exit(main())
