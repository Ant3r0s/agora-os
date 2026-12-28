#!/usr/bin/python
"""El Editor de Ágora: texto y código, con todas las versiones de cada archivo.

    editor.py [archivo[:línea]…]
"""
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path.home() / '.local/share/taller')]
from PyQt6.QtCore import QFileSystemWatcher, QRect, QRegularExpression, QSize, Qt, QTimer, QUrl  # noqa: E402
from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QSyntaxHighlighter, QTextCharFormat, QTextCursor, QTextDocument, QTextFormat  # noqa: E402
from PyQt6.QtWidgets import (QDialog, QFileDialog, QFrame, QHBoxLayout, QInputDialog, QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QSplitter, QStackedWidget,  # noqa: E402
                             QTabBar, QTextBrowser, QTextEdit, QVBoxLayout, QWidget)

import casa  # noqa: E402
import editor_motor as motor  # noqa: E402
import vitral  # noqa: E402
from archivos_piezas import behind, short  # noqa: E402
from casa import alive, ask, button, fill, label, under  # noqa: E402

APP = 'org.nimbo.Editor'
LOOSE = casa.STATE / 'editor-sueltos.json'               # lo escrito sin ponerle nombre
CONF = casa.CONF / 'editor.json'
NIGHT = {'comment': '#8aa5ab', 'string': '#9be8b8', 'number': '#ffcf7d', 'key': '#ff9f80', 'fn': '#8cd0ff', 'builtin': '#d0b0ff'}
DAY = {'comment': '#5f787e', 'string': '#0f7446', 'number': '#8f5a00', 'key': '#b53d16', 'fn': '#1559a8', 'builtin': '#6b3fb5'}


def conf(**changes):
    now = casa.read_json(CONF, {'solo': True, 'letra': 13, 'ajuste': False})
    if changes:
        now.update(changes)
        casa.write_json(CONF, now)
    return now


class Color(QSyntaxHighlighter):
    """Pinta lo que el motor ha calculado aparte. Mientras llega, la línea que escribes conserva lo que tenía."""

    def __init__(self, doc):
        super().__init__(doc)
        self.rows, self.formats = [], {}
        self.dress()

    def dress(self):
        for name, color in (NIGHT if vitral.dark() else DAY).items():
            f = self.formats[name] = QTextCharFormat()
            f.setForeground(QColor(color))
            f.setFontItalic(name == 'comment')

    def highlightBlock(self, _text):
        k = self.currentBlock().blockNumber()
        for x, n, name in self.rows[k] if k < len(self.rows) else ():
            self.setFormat(x, n, self.formats[name])

    def put(self, rows):
        """Solo repinta las líneas que cambian de color. Pintar no es escribir: mientras, no cuenta como cambio."""
        old, self.rows = self.rows, rows
        many = max(len(old), len(rows))
        other = [k for k in range(many) if k >= len(old) or k >= len(rows) or old[k] != rows[k]]
        if len(other) > 1500:
            return self.rehighlight()
        doc = self.document()
        for k in other:
            block = doc.findBlockByNumber(k)
            if block.isValid():
                self.rehighlightBlock(block)
        return None


class Margen(QWidget):
    def __init__(self, text):
        super().__init__(text)
        self.text = text

    def sizeHint(self):
        return QSize(self.text.margin(), 0)

    def paintEvent(self, event):
        self.text.paint_margin(event)


class Texto(QPlainTextEdit):
    PAIRS = {'(': ')', '[': ']', '{': '}'}

    def __init__(self, tab):
        super().__init__()
        self.tab = tab
        self.side = Margen(self)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth if conf()['ajuste'] else QPlainTextEdit.LineWrapMode.NoWrap)
        self.blockCountChanged.connect(lambda _: self.setViewportMargins(self.margin(), 0, 0, 0))
        self.updateRequest.connect(self.slide)
        self.cursorPositionChanged.connect(self.mark)
        self.found = []
        self.letter(conf()['letra'])

    def letter(self, size):
        font = QFont('Hack')
        font.setStyleHint(QFont.StyleHint.Monospace)
        font.setPixelSize(size)
        self.setStyleSheet(f'QPlainTextEdit{{font-family:"Hack";font-size:{size}px;border-radius:14px;padding:4px;}}')
        self.setFont(font)
        self.document().setDefaultFont(font)
        self.setTabStopDistance(QFontMetricsF(font).horizontalAdvance(' ') * 4)
        self.setViewportMargins(self.margin(), 0, 0, 0)

    def margin(self):
        return 22 + round(QFontMetricsF(self.document().defaultFont()).horizontalAdvance('9')) * max(3, len(str(self.blockCount())))

    def slide(self, rect, dy):
        self.side.scroll(0, dy) if dy else self.side.update(0, rect.y(), self.side.width(), rect.height())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        r = self.contentsRect()
        self.side.setGeometry(QRect(r.left() + 4, self.viewport().geometry().top(), self.margin(), self.viewport().height()))

    def paint_margin(self, event):
        p = QPainter(self.side)
        p.setFont(self.document().defaultFont())
        block, now = self.firstVisibleBlock(), self.textCursor().blockNumber()
        top = self.blockBoundingGeometry(block).translated(self.contentOffset()).top()
        while block.isValid() and top <= event.rect().bottom():
            high = self.blockBoundingRect(block).height()
            if block.isVisible() and top + high >= event.rect().top():
                here = block.blockNumber() == now
                p.setPen(QColor('#ff8f6b' if vitral.dark() else '#b8441f') if here else QColor('#7f989e' if vitral.dark() else '#6d858a'))
                p.drawText(0, round(top), self.side.width() - 12, round(self.fontMetrics().height()), Qt.AlignmentFlag.AlignRight, str(block.blockNumber() + 1))
            block, top = block.next(), top + high

    def extra(self, a, n, color, whole=False):
        s = QTextEdit.ExtraSelection()
        s.format.setBackground(color)
        if whole:
            s.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
        s.cursor = QTextCursor(self.document())
        s.cursor.setPosition(a)
        s.cursor.setPosition(a + n, QTextCursor.MoveMode.KeepAnchor)
        return s

    def mark(self):
        """La línea donde estás, su paréntesis y lo encontrado."""
        at = self.textCursor()
        rows = [self.extra(at.position(), 0, QColor(255, 255, 255, 16) if vitral.dark() else QColor(16, 60, 70, 14), True)]
        rows += [self.extra(a, n, QColor(245, 178, 29, 95)) for a, n in self.found[:2000]]
        pair = self.partner(at.position())
        if pair:
            rows += [self.extra(k, 1, QColor(255, 143, 107, 110)) for k in pair]
        self.setExtraSelections(rows)
        self.side.update()
        self.tab.window_.where()

    def partner(self, at):
        doc = self.document()
        for k in (at - 1, at):
            c = doc.characterAt(k) if k >= 0 else ''
            for a, b in self.PAIRS.items():
                if c in (a, b):
                    step, deep, j = (1 if c == a else -1), 0, k
                    while 0 <= j < doc.characterCount() and abs(j - k) < 20000:
                        x = doc.characterAt(j)
                        deep += (x == c) - (x == (b if c == a else a))
                        if not deep:
                            return k, j
                        j += step
        return None

    # ----- teclas de escribir código -----
    def keyPressEvent(self, event):
        key, mods, at = event.key(), event.modifiers(), self.textCursor()
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not mods:
            line = at.block().text()[:at.positionInBlock()]
            pad = re.match(r'[ \t]*', line)[0]
            if line.rstrip().endswith((':', '{', '[', '(')) and self.tab.code:
                pad += self.tab.pad
            at.insertText('\n' + pad)
            return self.ensureCursorVisible()
        if key == Qt.Key.Key_Tab and not mods:
            return self.shift(1) if at.hasSelection() and self.lines_of()[0] != self.lines_of()[1] else at.insertText(self.tab.pad)
        if key == Qt.Key.Key_Backtab:
            return self.shift(-1)
        if key == Qt.Key.Key_Home and not mods:
            block = at.block()
            first = block.position() + len(block.text()) - len(block.text().lstrip())
            at.setPosition(first if at.position() != first else block.position())
            return self.setTextCursor(at)
        return super().keyPressEvent(event)

    def lines_of(self):
        at, doc = self.textCursor(), self.document()
        a, b = doc.findBlock(at.selectionStart()), doc.findBlock(at.selectionEnd())
        last = b.blockNumber() - (1 if b.position() == at.selectionEnd() and b != a else 0)
        return a.blockNumber(), last

    def change(self, fn):
        """Cambia las líneas elegidas de una vez, para que un solo Deshacer lo quite."""
        a, b = self.lines_of()
        doc = self.document()
        first, last = doc.findBlockByNumber(a), doc.findBlockByNumber(b)
        at = QTextCursor(first)
        at.setPosition(last.position() + last.length() - 1, QTextCursor.MoveMode.KeepAnchor)
        old = at.selectedText().split('\u2029')
        new = fn(old)
        at.insertText('\n'.join(new))
        back = QTextCursor(doc.findBlockByNumber(a))
        back.setPosition(first.position() + sum(len(x) + 1 for x in new) - 1, QTextCursor.MoveMode.KeepAnchor)
        self.setTextCursor(back)

    def shift(self, way):
        pad = self.tab.pad
        self.change(lambda rows: [pad + r if r.strip() else r for r in rows] if way > 0 else [r[len(pad):] if r.startswith(pad) else r.lstrip(' \t') if len(r) - len(r.lstrip(' \t')) < len(pad) else r[1:] for r in rows])

    def comment(self):
        sign = self.tab.sign

        def flip(rows):
            full = [r for r in rows if r.strip()]
            if full and all(r.lstrip().startswith(sign) for r in full):
                return [re.sub(r'^(\s*)' + re.escape(sign) + ' ?', r'\1', r) for r in rows]
            low = min((len(r) - len(r.lstrip()) for r in full), default=0)
            return [r[:low] + sign + ' ' + r[low:] if r.strip() else r for r in rows]
        self.change(flip)

    def double(self):
        a, b = self.lines_of()
        doc = self.document()
        text = '\n'.join(doc.findBlockByNumber(k).text() for k in range(a, b + 1))
        at = QTextCursor(doc.findBlockByNumber(b))
        at.movePosition(QTextCursor.MoveOperation.EndOfBlock)
        at.insertText('\n' + text)

    def carry(self, way):
        a, b = self.lines_of()
        doc = self.document()
        if a + way < 0 or b + way >= doc.blockCount():
            return
        lo, hi = min(a, a + way), max(b, b + way)
        rows = [doc.findBlockByNumber(k).text() for k in range(lo, hi + 1)]
        rows = rows[1:] + rows[:1] if way < 0 else rows[-1:] + rows[:-1]
        at = QTextCursor(doc.findBlockByNumber(lo))
        end = doc.findBlockByNumber(hi)
        at.setPosition(end.position() + end.length() - 1, QTextCursor.MoveMode.KeepAnchor)
        at.insertText('\n'.join(rows))
        pick = QTextCursor(doc.findBlockByNumber(a + way))
        end = doc.findBlockByNumber(b + way)
        pick.setPosition(end.position() + end.length() - 1, QTextCursor.MoveMode.KeepAnchor)
        self.setTextCursor(pick)

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.tab.window_.zoom(1 if event.angleDelta().y() > 0 else -1)
            return event.accept()
        return super().wheelEvent(event)

    def contextMenuEvent(self, event):
        menu = self.createStandardContextMenu()
        menu.addSeparator()
        fill(menu, self.tab.window_.ask_rows())
        menu.exec(event.globalPos())

    def canInsertFromMimeData(self, data):
        return not data.hasUrls() and super().canInsertFromMimeData(data)


class Propuesta(QFrame):
    """Un cambio que propone la IA. No toca nada hasta que lo aceptas."""

    def __init__(self, window):
        super().__init__()
        self.window_, self.at = window, None
        self.setObjectName('card')
        self.setMinimumWidth(270)
        box = QVBoxLayout(self)
        self.title = label('', 'laminaTitulo', True)
        box.addWidget(self.title)
        self.diff = QTextBrowser()
        box.addWidget(self.diff, 1)
        row = QHBoxLayout()
        row.addWidget(button('Aceptar', self.take, 'Con Ctrl+Z vuelve lo de antes', 'primary'))
        row.addWidget(button('Descartar', self.drop))
        row.addStretch()
        box.addLayout(row)
        self.hide()

    def show_it(self, sheet, text, where, who):
        at = sheet.text.textCursor()
        if where == 'todo':
            at.select(QTextCursor.SelectionType.Document)
        elif where == 'cursor' and at.hasSelection():
            at.setPosition(at.selectionEnd())
        self.at, self.sheet, self.new = at, sheet, text
        now = sheet.words()
        whole = sheet.text.toPlainText()
        after = whole[:at.selectionStart()] + text + whole[at.selectionEnd():]
        rows = motor.differences(now, after)
        if not rows:
            return False
        self.title.setText('Propuesta' + (f' de {who}' if who else ''))
        self.diff.setHtml(painted(rows))
        self.window_.old.hide()
        self.window_.b_time.setChecked(False)
        self.show()
        return True

    def take(self):
        if alive(self.sheet) and self.at:
            spot = self.at.selectionStart()
            self.at.insertText(self.new)                 # una sola edición: Deshacer la quita entera
            self.at.setPosition(spot)
            self.sheet.text.setTextCursor(self.at)
            self.window_.say('Hecho. Con Ctrl+Z vuelves a como estaba.')
        self.drop()

    def drop(self):
        self.at = None
        self.hide()
        if self.window_.tab():
            self.window_.tab().text.setFocus()


def painted(rows):
    """Las diferencias, en verde y rojo."""
    import html
    look, dark = {'+': ('#1d5a43', '#d3f0e2'), '-': ('#66362f', '#fbdcd5')}, vitral.dark()
    out = [f'<div style="background:{look[s][not dark]}">{s} {html.escape(t) or "&nbsp;"}</div>' if s in look else '<div>⋯</div>' if s == '@' else f'<div>&nbsp; {html.escape(t) or "&nbsp;"}</div>' for s, t in rows]
    return '<div style="font-family:Hack;font-size:11px;white-space:pre-wrap">' + ''.join(out) + '</div>'


class Hoja(QWidget):
    """Un archivo abierto."""

    def __init__(self, window, path='', text='', shape=None, ident=''):
        super().__init__()
        self.window_, self.path, self.ident = window, path, ident or str(time.time_ns())
        self.shape = shape or {'code': 'utf-8', 'lines': '\n', 'raro': False}
        self.lex, self.pad = motor.lexer(path, text), motor.indent_of(text)
        self.sign, self.code = motor.comment_of(self.lex), self.lex.name not in ('Text only', 'Markdown')
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        self.stack, self.text, self.view = QStackedWidget(), Texto(self), None
        self.stack.addWidget(self.text)
        box.addWidget(self.stack)
        self.color = Color(self.text.document())
        self.text.setPlainText(text)
        self.text.document().setModified(False)
        self.saved, self.stamp, self.turn, self.failed, self.painting = text, 0, 0, False, False
        self.stamp = os.stat(path).st_mtime_ns if path and os.path.exists(path) else 0
        self.soon, self.later = QTimer(self, singleShot=True, interval=140), QTimer(self, singleShot=True, interval=1600)
        self.soon.timeout.connect(self.paint)
        self.later.timeout.connect(self.auto)
        self.text.textChanged.connect(self.typed)
        self.paint()

    def name(self):
        if self.path:
            return Path(self.path).name
        first = next((x.strip() for x in self.text.document().toPlainText()[:400].split('\n') if x.strip()), '')
        return first[:24] or 'Nuevo'

    def typed(self):
        if self.painting:
            return
        self.soon.start()
        self.later.start()
        self.window_.titles()

    def words(self):
        return self.text.toPlainText()

    def dirty(self):
        return self.words() != self.saved

    def paint(self):
        self.turn += 1
        turn, lex = self.turn, self.lex
        if self.text.document().characterCount() > motor.BIG:
            return
        text = self.words()

        def got(rows):
            if turn == self.turn and isinstance(rows, list):
                self.painting = True
                try:
                    self.color.put(rows)
                finally:
                    self.painting = False
        behind(self, lambda: motor.paint(lex, text), got, 'editor-color', 1)
        if self.view is not None and self.stack.currentWidget() is self.view:
            self.preview()

    def auto(self):
        if self.path and conf()['solo'] and not self.failed:
            self.save(True)
        elif not self.path:
            self.window_.shell.keep_loose()

    def save(self, quiet=False):
        """Escribe el archivo. Si alguien lo ha cambiado por fuera, antes pregunta."""
        if not self.path:
            return False
        text = self.words()
        if text == self.saved and self.stamp:
            return True
        try:
            now = os.stat(self.path).st_mtime_ns if os.path.exists(self.path) else 0
            if self.stamp and now != self.stamp:
                if now and motor.read(self.path)[0] != self.saved:
                    self.window_.clash(self)
                    return False
            motor.remember(self.path, self.saved)
            self.stamp = motor.write(self.path, text, self.shape)
        except (OSError, motor.Raro) as error:
            self.failed = True
            self.window_.say('No tienes permiso para cambiar este archivo.' if isinstance(error, PermissionError) else f'No se ha guardado: {error}', 'Guardar como…', self.window_.save_as, 12)
            return False
        self.failed = False
        self.saved = text
        self.text.document().setModified(False)
        motor.remember(self.path, text, 40)
        self.window_.titles()
        self.window_.watch()
        if not quiet:
            self.window_.say('Guardado')
        return True

    def put(self, text):
        """Cambia todo el texto como una sola edición: Deshacer vuelve."""
        spot = self.text.textCursor().position()
        at = QTextCursor(self.text.document())
        at.select(QTextCursor.SelectionType.Document)
        at.insertText(text)
        at.setPosition(min(spot, len(text)))
        self.text.setTextCursor(at)

    def go(self, line):
        block = self.text.document().findBlockByNumber(max(0, line - 1))
        if block.isValid():
            self.text.setTextCursor(QTextCursor(block))
            self.text.centerCursor()

    def markdown(self):
        return self.lex.name == 'Markdown' or Path(self.path).suffix.lower() in ('.md', '.markdown')

    def preview(self, on=True):
        if self.view is None:
            self.view = QTextBrowser()
            self.view.setOpenLinks(False)
            self.view.anchorClicked.connect(self.window_.follow)
            self.view.document().setDocumentMargin(30)
            self.stack.addWidget(self.view)
        if on:
            spot = self.view.verticalScrollBar().value()
            self.view.document().setBaseUrl(QUrl.fromLocalFile(self.path or str(casa.HOME) + '/'))
            self.view.document().setMarkdown(self.words(), QTextDocument.MarkdownFeature.MarkdownDialectGitHub | QTextDocument.MarkdownFeature.MarkdownNoHTML)
            self.view.verticalScrollBar().setValue(spot)
        self.stack.setCurrentWidget(self.view if on else self.text)


class Versiones(QFrame):
    """A la derecha: todas las versiones de este archivo y en qué cambian."""

    def __init__(self, window):
        super().__init__()
        self.window_ = window
        self.setObjectName('card')
        self.setMinimumWidth(270)
        box = QVBoxLayout(self)
        head = QHBoxLayout()
        head.addWidget(label('Versiones', 'laminaTitulo'), 1)
        head.addWidget(button('✕', lambda: window.b_time.click(), 'Cerrar'))
        box.addLayout(head)
        self.list = QListWidget()
        self.list.setMaximumHeight(210)
        self.list.setAccessibleName('Versiones guardadas')
        self.list.currentItemChanged.connect(lambda i, _: i and self.show_one(i))
        box.addWidget(self.list)
        self.diff = QTextBrowser()
        box.addWidget(self.diff, 1)
        self.b_back = button('Volver a esta', self.back, 'Deshacer sigue funcionando', 'primary')
        box.addWidget(self.b_back)

    def fill(self):
        tab = self.window_.tab()
        self.list.clear()
        self.diff.clear()
        self.b_back.setEnabled(False)
        if not tab or not tab.path:
            return self.diff.setPlainText('Guárdalo primero con un nombre.')
        if motor.secret(tab.path):
            return self.diff.setPlainText('De los archivos con claves no se guardan copias.')
        now = datetime.now().date()
        for ident, at in motor.versions(tab.path):
            t = datetime.fromtimestamp(at)
            item = QListWidgetItem(('hoy' if t.date() == now else 'ayer' if (now - t.date()).days == 1 else t.strftime('%d/%m')) + t.strftime(' %H:%M:%S'))
            item.setData(Qt.ItemDataRole.UserRole, ident)
            self.list.addItem(item)
        if not self.list.count():
            self.diff.setPlainText('Todavía no hay ninguna. Se guarda una cada vez que cambias algo.')
        return None

    def show_one(self, item):
        self.old = motor.version(item.data(Qt.ItemDataRole.UserRole))
        rows = motor.differences(self.old, self.window_.tab().words())
        self.b_back.setEnabled(bool(rows))
        self.diff.setHtml(painted(rows) if rows else 'Es igual que ahora.')

    def back(self):
        self.window_.tab().put(self.old)
        self.window_.say('Has vuelto a esa versión. Con Ctrl+Z regresas.')
        self.show_one(self.list.currentItem())


class Buscar(QFrame):
    def __init__(self, window):
        super().__init__()
        self.window_ = window
        self.setObjectName('card')
        box = QVBoxLayout(self)
        box.setContentsMargins(10, 6, 8, 6)
        box.setSpacing(5)
        row = QHBoxLayout()
        self.what, self.put, self.count = QLineEdit(), QLineEdit(), label('', 'muted')
        self.what.setPlaceholderText('Buscar')
        self.what.setAccessibleName('Buscar')
        self.put.setPlaceholderText('Cambiar por')
        self.put.setAccessibleName('Cambiar por')
        self.b_case, self.b_rule = button('Aa', self.find, 'Distinguir mayúsculas', 'mini', True), button('.*', self.find, 'Expresión regular', 'mini', True)
        for w in (self.what, self.count, self.b_case, self.b_rule, button('↑', lambda: self.step(-1), 'Anterior (Mayús+F3)'), button('↓', lambda: self.step(1), 'Siguiente (F3)'), button('✕', self.shut, 'Cerrar (Esc)')):
            row.addWidget(w, 1 if w is self.what else 0)
        box.addLayout(row)
        self.second = QWidget()
        row = QHBoxLayout(self.second)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.put, 1)
        row.addWidget(button('Cambiar', self.change))
        row.addWidget(button('Cambiar todos', self.change_all))
        box.addWidget(self.second)
        self.what.textChanged.connect(lambda _: self.find())
        self.what.returnPressed.connect(lambda: self.step(1))
        self.hide()

    def begin(self, change=False):
        tab = self.window_.tab()
        if not tab:
            return
        chosen = tab.text.textCursor().selectedText()
        self.second.setVisible(change)
        self.show()
        if chosen and '\u2029' not in chosen:
            self.what.setText(chosen)
        self.what.setFocus()
        self.what.selectAll()
        self.find()

    def shut(self):
        self.hide()
        tab = self.window_.tab()
        if tab:
            tab.text.found = []
            tab.text.mark()
            tab.text.setFocus()

    def rule(self):
        text = self.what.text()
        rule = QRegularExpression(text if self.b_rule.isChecked() else QRegularExpression.escape(text), QRegularExpression.PatternOption.MultilineOption)
        if not self.b_case.isChecked():
            rule.setPatternOptions(rule.patternOptions() | QRegularExpression.PatternOption.CaseInsensitiveOption)
        return rule

    def find(self):
        tab = self.window_.tab()
        if not tab:
            return
        rule, rows = self.rule(), []
        if self.what.text() and rule.isValid():
            it = rule.globalMatch(tab.words())
            while it.hasNext() and len(rows) < 20000:
                m = it.next()
                if m.capturedLength():
                    rows.append((m.capturedStart(), m.capturedLength()))
        tab.text.found = rows
        tab.text.mark()
        self.count.setText('' if not self.what.text() else 'No es una expresión válida' if not rule.isValid() else f'{len(rows)}' if rows else 'nada')

    def step(self, way):
        tab = self.window_.tab()
        self.find()
        rows = tab.text.found if tab else []
        if rows:
            at = tab.text.textCursor()
            k = next((k for k, r in enumerate(rows) if r[0] >= at.selectionEnd()), 0) if way > 0 else next((k for k in range(len(rows) - 1, -1, -1) if rows[k][0] < at.selectionStart()), len(rows) - 1)
            at.setPosition(rows[k][0])
            at.setPosition(sum(rows[k]), QTextCursor.MoveMode.KeepAnchor)
            tab.text.setTextCursor(at)
            tab.text.centerCursor()
            self.count.setText(f'{k + 1} de {len(rows)}')

    def by(self, piece):
        """Lo que va en su lugar. Con expresión regular valen \\1, \\2…"""
        if not self.b_rule.isChecked():
            return self.put.text()
        m = self.rule().match(piece)
        return re.sub(r'\\(\d)|\\n|\\t', lambda x: m.captured(int(x[1])) if x[1] else '\n' if x[0] == '\\n' else '\t', self.put.text())

    def change(self):
        tab = self.window_.tab()
        at = tab.text.textCursor() if tab else None
        if at and (at.selectionStart(), at.selectionEnd() - at.selectionStart()) in tab.text.found:
            at.insertText(self.by(at.selectedText()))
        self.step(1)

    def change_all(self):
        tab = self.window_.tab()
        self.find()
        rows = list(tab.text.found) if tab else []
        if rows:
            at = QTextCursor(tab.text.document())
            at.beginEditBlock()
            for a, n in reversed(rows):
                at.setPosition(a)
                at.setPosition(a + n, QTextCursor.MoveMode.KeepAnchor)
                at.insertText(self.by(at.selectedText()))
            at.endEditBlock()
            self.window_.say(f'{len(rows)} cambios' if len(rows) > 1 else 'Un cambio', 'Deshacer', tab.text.undo)
            self.find()

    def keyPressEvent(self, event):
        self.shut() if event.key() == Qt.Key.Key_Escape else super().keyPressEvent(event)


class Rapido(QDialog):
    """Ctrl+P: abrir un archivo del proyecto escribiendo un trozo de su nombre."""

    def __init__(self, window, folder):
        super().__init__(window)
        self.setWindowTitle('Abrir del proyecto')
        self.setStyleSheet(vitral.sheet() + 'QDialog{background:%s;}' % ('#143645' if vitral.dark() else '#f6faf7'))
        self.resize(560, 420)
        self.window_, self.folder, self.names = window, folder, []
        box = QVBoxLayout(self)
        self.line, self.list = QLineEdit(), QListWidget()
        self.line.setPlaceholderText(f'Archivo de {folder.name}')
        self.line.setAccessibleName('Nombre del archivo')
        box.addWidget(self.line)
        box.addWidget(self.list, 1)
        self.line.textChanged.connect(self.filter)
        self.line.returnPressed.connect(self.take)
        self.list.itemActivated.connect(lambda _: self.take())
        behind(self, lambda: motor.files_in(folder), self.got, 'editor-lista', 1)

    def got(self, names):
        if isinstance(names, list):
            self.names = names
            self.filter(self.line.text())

    def filter(self, text):
        rule = re.compile('.*?'.join(map(re.escape, text.replace(' ', ''))), re.I)
        hits = []
        for n in self.names:
            m = rule.search(n)
            if m:
                hits.append((len(m[0]), text.lower() not in Path(n).name.lower(), len(n), n))
        self.list.clear()
        self.list.addItems([h[3] for h in sorted(hits)[:80]])
        self.list.setCurrentRow(0)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Down, Qt.Key.Key_Up):
            self.list.setCurrentRow(max(0, min(self.list.count() - 1, self.list.currentRow() + (1 if event.key() == Qt.Key.Key_Down else -1))))
        else:
            super().keyPressEvent(event)

    def take(self):
        item = self.list.currentItem()
        if item:
            self.accept()
            self.window_.open_path(str(self.folder / item.text()))


# ---------- la ventana ----------
class Ventana(casa.Ventana):
    def __init__(self, shell):
        super().__init__(shell, 'Editor', (1080, 740))
        self.gone = []
        self.setAcceptDrops(True)
        box = QVBoxLayout(self)
        box.setContentsMargins(10, 8, 10, 8)
        box.setSpacing(6)
        top = QHBoxLayout()
        top.setSpacing(3)
        self.bar = QTabBar()
        self.bar.setTabsClosable(True)
        self.bar.setMovable(True)
        self.bar.setExpanding(False)
        self.bar.setDrawBase(False)
        self.bar.setUsesScrollButtons(True)
        self.bar.setElideMode(Qt.TextElideMode.ElideMiddle)
        self.bar.currentChanged.connect(self.switched)
        self.bar.tabCloseRequested.connect(self.close_tab)
        self.bar.tabMoved.connect(self.moved)
        top.addWidget(self.bar, 1)
        top.addWidget(button('+', self.new, 'Nuevo (Ctrl+N)'))
        self.b_see = button('Ver', self.see, 'Cómo queda el Markdown (Ctrl+E)', 'mini', True)
        self.b_ask = button('Explícame esto', self.explain, 'Lo que has elegido, o el archivo. Va a la conversación y tú decides si se envía')
        self.b_time = button('Versiones', self.times, 'Volver a como estaba antes (F8)', 'mini', True)
        self.b_run = button('Ejecutar', self.run, 'En una terminal (F5)')
        self.b_more = button('⋯', self.more, 'Más')
        for b in (self.b_see, self.b_run, self.b_ask, self.b_time, self.b_more):
            top.addWidget(b)
        box.addLayout(top)
        self.band = QFrame()
        self.band.setObjectName('card')
        line = QHBoxLayout(self.band)
        line.setContentsMargins(12, 5, 6, 5)
        self.band_text = label('', '', True)
        line.addWidget(self.band_text, 1)
        line.addWidget(button('Quedarme con lo mío', lambda: self.settle(True)))
        line.addWidget(button('Cargar lo nuevo', lambda: self.settle(False)))
        self.band.hide()
        box.addWidget(self.band)
        self.seek = Buscar(self)
        box.addWidget(self.seek)
        self.split = QSplitter(Qt.Orientation.Horizontal)
        self.split.setChildrenCollapsible(False)
        self.split.setHandleWidth(8)
        self.pile = QStackedWidget()
        self.old = Versiones(self)
        self.old.hide()
        self.split.addWidget(self.pile)
        self.split.addWidget(self.old)
        self.offer = Propuesta(self)
        self.split.addWidget(self.offer)
        self.split.setStretchFactor(0, 1)
        self.split.setSizes([720, 340, 340])
        box.addWidget(self.split, 1)
        foot = QHBoxLayout()
        self.at, self.kind = label('', 'muted'), label('', 'muted')
        foot.addWidget(self.at, 1)
        foot.addWidget(self.kind)
        box.addLayout(foot)
        self.watcher = QFileSystemWatcher(self)
        self.watcher.fileChanged.connect(lambda p: QTimer.singleShot(250, lambda: alive(self) and self.outside(p)))
        T = self.text
        self.keys([('Ctrl+N', self.new), ('Ctrl+T', self.new), ('Ctrl+O', self.choose), ('Ctrl+S', self.save), ('Ctrl+Shift+S', self.save_as), ('Ctrl+Shift+P', self.paper), ('Ctrl+W', lambda: self.close_tab(self.bar.currentIndex())), ('Ctrl+Shift+T', self.reopen),
                   ('Ctrl+F', self.seek.begin), (['Ctrl+H', 'Ctrl+R'], lambda: self.seek.begin(True)), ('F3', lambda: self.seek.step(1)), ('Shift+F3', lambda: self.seek.step(-1)), ('Ctrl+G', self.to_line), ('Ctrl+P', self.quick),
                   (['Ctrl+/', 'Ctrl+Shift+7'], lambda: T().comment()), ('Ctrl+D', lambda: T().double()), ('Alt+Up', lambda: T().carry(-1)), ('Alt+Down', lambda: T().carry(1)), ('F8', self.b_time.click), ('F5', self.run), ('Ctrl+E', self.b_see.click),
                   (['Ctrl++', 'Ctrl+='], lambda: self.zoom(1)), ('Ctrl+-', lambda: self.zoom(-1)), (['Ctrl+Tab', 'Ctrl+PgDown'], lambda: self.turn(1)), (['Ctrl+Shift+Tab', 'Ctrl+PgUp'], lambda: self.turn(-1))])

    # ----- pestañas -----
    def tab(self):
        return self.pile.currentWidget()

    def text(self):
        return self.tab().text

    def tabs(self):
        return [self.pile.widget(k) for k in range(self.pile.count())]

    def add(self, sheet):
        first = self.tab()
        blank = first if first and not first.path and not first.words() and not sheet.ident.startswith('=') else None
        self.pile.addWidget(sheet)
        self.bar.addTab(sheet.name())
        if blank and self.pile.count() > 1:
            k = self.pile.indexOf(blank)
            self.pile.removeWidget(blank)
            self.bar.removeTab(k)
            blank.deleteLater()
        self.bar.setCurrentIndex(self.pile.indexOf(sheet))
        self.pile.setCurrentWidget(sheet)
        self.switched(self.bar.currentIndex())
        self.watch()
        sheet.text.setFocus()
        return sheet

    def new(self):
        s = Hoja(self)
        s.ident = '=' + s.ident                          # pedido a propósito: no se sustituye al abrir otro
        return self.add(s)

    def moved(self, a, b):
        w = self.pile.widget(a)
        self.pile.removeWidget(w)
        self.pile.insertWidget(b, w)
        self.pile.setCurrentIndex(self.bar.currentIndex())

    def switched(self, k):
        if hasattr(self, 'offer') and self.offer.at:
            self.offer.drop()                            # la propuesta era para la otra pestaña
        if 0 <= k < self.pile.count():
            self.pile.setCurrentIndex(k)
            tab = self.tab()
            self.b_see.setVisible(tab.markdown())
            self.b_see.setChecked(tab.view is not None and tab.stack.currentWidget() is tab.view)
            self.b_run.setVisible(bool(self.command()))
            self.band.hide()
            self.titles()
            self.where()
            if self.old.isVisible():
                self.old.fill()
            if self.seek.isVisible():
                self.seek.find()

    def turn(self, way):
        if self.bar.count():
            self.bar.setCurrentIndex((self.bar.currentIndex() + way) % self.bar.count())

    def titles(self):
        for k, t in enumerate(self.tabs()):
            if k < self.bar.count():
                self.bar.setTabText(k, ('• ' if t.path and t.text.document().isModified() else '') + t.name())
                self.bar.setTabToolTip(k, t.path or 'Sin guardar con nombre. No se pierde al cerrar.')
        t = self.tab()
        if t:
            self.setWindowTitle(t.name())

    def where(self):
        t = self.tab()
        if t:
            c = t.text.textCursor()
            many = abs(c.selectionEnd() - c.selectionStart())
            self.at.setText(f'Línea {c.blockNumber() + 1}, columna {c.positionInBlock() + 1}' + (f', {many} letras elegidas' if many else ''))
            self.kind.setText('  '.join(x for x in (short(str(Path(t.path).parent)) if t.path else '', '' if t.lex.name == 'Text only' else t.lex.name, t.shape['code'] if t.shape['code'] != 'utf-8' else '', 'CRLF' if t.shape['lines'] != '\n' else '') if x))

    def close_tab(self, k):
        t = self.pile.widget(k)
        if not t or not self.done(t):
            return
        if t.path:
            self.gone.append(t.path)
        self.pile.removeWidget(t)
        self.bar.removeTab(k)
        t.deleteLater()
        self.watch()
        if not self.pile.count():
            self.close()
        else:
            self.switched(self.bar.currentIndex())

    def done(self, t):
        """Que no se pierda nada al cerrar esa pestaña."""
        if not t.path:
            if not t.words().strip():
                return True
            said = ask(self, 'Esto no tiene nombre', t.name(), (), (('no', 'Seguir', ''), ('tirar', 'Tirarlo', 'danger'), ('si', 'Guardar como…', 'primary')))
            if said == 'si':
                return self.save_as(t)
            return said == 'tirar'
        if not t.dirty():
            return True
        if conf()['solo'] and not t.failed and t.save(True):
            return True
        said = ask(self, 'Hay cambios sin guardar', t.name(), (), (('no', 'Seguir', ''), ('tirar', 'Descartarlos', 'danger'), ('si', 'Guardar', 'primary')))
        return said == 'tirar' or said == 'si' and t.save()

    def reopen(self):
        while self.gone:
            path = self.gone.pop()
            if os.path.isfile(path):
                return self.open_path(path)
        return None

    # ----- archivos -----
    def open_path(self, path, line=0):
        path = os.path.abspath(path)
        for k, t in enumerate(self.tabs()):
            if t.path == path:
                self.bar.setCurrentIndex(k)
                if line:
                    t.go(line)
                return t
        if os.path.isdir(path):
            return casa.show_in_folder(path)
        try:
            text, shape = motor.read(path) if os.path.exists(path) else ('', None)
        except (OSError, motor.Raro) as error:
            if not self.pile.count():
                self.new()
            return self.say(str(error) if isinstance(error, motor.Raro) else 'No se puede leer ese archivo.', 'Abrir con otro', lambda: casa.show_in_folder(path))
        sheet = self.add(Hoja(self, path, text, shape))
        if not os.access(path, os.W_OK) and os.path.exists(path):
            sheet.text.setReadOnly(True)
            self.say('Solo lectura: este archivo es del sistema.')
        elif text:
            motor.remember(path, text)
        if line:
            sheet.go(line)
        return sheet

    def choose(self):
        t = self.tab()
        names, _ = QFileDialog.getOpenFileNames(self, 'Abrir', str(Path(t.path).parent if t and t.path else casa.special('Documentos')))
        for n in names[:20]:
            self.open_path(n)

    def save(self):
        t = self.tab()
        return t.save() if t and t.path else self.save_as()

    def paper(self):
        """Imprime lo que ves, esté guardado o no."""
        import tempfile

        import imprimir
        t = self.tab()
        if not t or not t.words().strip():
            return self.say('No hay nada que imprimir.')
        hand, path = tempfile.mkstemp('.txt', 'nimbo-', os.environ.get('XDG_RUNTIME_DIR') or None)
        with os.fdopen(hand, 'w', encoding='utf-8') as f:
            f.write(t.words())
        return imprimir.show(self, path, t.name(), True, lambda: os.path.exists(path) and os.unlink(path))

    def save_as(self, tab=None):
        t = tab or self.tab()
        name = re.sub(r'[/\0]', ' ', t.name()) + ('' if '.' in t.name() else '.txt')
        path, _ = QFileDialog.getSaveFileName(self, 'Guardar como', t.path or str(casa.special('Documentos') / name))
        if not path:
            return False
        old = t.path
        t.path, t.stamp, t.failed, was = path, 0, False, t.saved
        t.saved = '' if not old else was
        t.stamp = os.stat(path).st_mtime_ns if os.path.exists(path) else 0
        if t.stamp:                                      # el diálogo ya ha preguntado; lo que había queda en las versiones
            try:
                t.saved = motor.read(path)[0]
            except (OSError, motor.Raro):
                t.stamp = 0
        if t.words() == t.saved:
            t.saved = None
        ok = t.save()
        t.lex = motor.lexer(path, t.words())
        t.sign, t.code = motor.comment_of(t.lex), t.lex.name not in ('Text only', 'Markdown')
        t.text.setReadOnly(False)
        t.paint()
        self.shell.keep_loose()
        self.switched(self.bar.currentIndex())
        return ok

    def watch(self):
        have, want = set(self.watcher.files()), {t.path for t in self.tabs() if t.path and os.path.exists(t.path)}
        if have - want:
            self.watcher.removePaths(list(have - want))
        if want - have:
            self.watcher.addPaths(list(want - have))

    def outside(self, path):
        """Otro programa ha cambiado el archivo."""
        t = next((t for t in self.tabs() if t.path == path), None)
        self.watch()
        if not t or not os.path.exists(path) or os.stat(path).st_mtime_ns == t.stamp:
            return
        try:
            text, shape = motor.read(path)
        except (OSError, motor.Raro):
            return
        if text == t.words():
            t.saved, t.stamp = text, os.stat(path).st_mtime_ns
        elif not t.dirty():
            t.later.stop()
            t.put(text)
            t.saved, t.shape, t.stamp = text, shape, os.stat(path).st_mtime_ns
            t.later.stop()
            t.text.document().setModified(False)
            motor.remember(path, text)
        else:
            self.clash(t)
        self.titles()

    def clash(self, t):
        if t is self.tab():
            self.band_text.setText('Otro programa ha cambiado este archivo mientras lo editabas.')
            self.band.show()
        t.failed = True

    def settle(self, mine):
        t = self.tab()
        self.band.hide()
        text, shape = motor.read(t.path)
        motor.remember(t.path, text)                     # lo de fuera también queda en las versiones
        motor.remember(t.path, t.words())
        t.failed, t.saved, t.stamp = False, text, os.stat(t.path).st_mtime_ns
        if mine:
            t.save()
        else:
            t.put(text)
            t.shape = shape
            self.titles()

    # ----- acciones -----
    def see(self):
        t = self.tab()
        if t and t.markdown():
            t.preview(self.b_see.isChecked())
        else:
            self.b_see.setChecked(False)

    def follow(self, url):
        if url.scheme() in ('http', 'https'):
            casa.run(['/usr/bin/python', casa.HERE / 'navegador.py', url.toString()])
        elif self.tab().path:
            path = Path(self.tab().path).parent / url.path()
            if path.is_file():
                self.open_path(str(path))

    def times(self):
        self.old.setVisible(self.b_time.isChecked())
        if self.b_time.isChecked():
            self.old.fill()

    def zoom(self, way):
        size = max(9, min(30, conf()['letra'] + way))
        conf(letra=size)
        for w in self.shell.windows:
            for t in w.tabs():
                t.text.letter(size)

    def to_line(self):
        if self.tab():
            n, ok = QInputDialog.getInt(self, 'Ir a la línea', 'Línea:', self.text().textCursor().blockNumber() + 1, 1, self.text().blockCount())
            if ok:
                self.tab().go(n)

    def project(self):
        t = self.tab()
        here = Path(t.path).parent if t and t.path else casa.special('Documentos')
        return next((p for p in (here, *here.parents) if (p / '.git').exists() and p != casa.HOME), here)

    def quick(self):
        Rapido(self, self.project()).exec()

    def command(self):
        t = self.tab()
        if not t or not t.path:
            return None
        end = Path(t.path).suffix
        first = t.words()[:200].split('\n')[0]
        how = {'.py': ['python3'], '.sh': ['bash'], '.js': ['node'], '.rb': ['ruby'], '.lua': ['lua'], '.pl': ['perl']}.get(end) or (first[2:].strip().split() if first.startswith('#!') else None)
        return [*how, t.path] if how else None

    def run(self):
        """En una terminal a la vista. Al acabar se queda abierta para leer lo que ha dicho."""
        what = self.command()
        if what and self.tab().save(True) is not False:
            folder = str(Path(self.tab().path).parent)
            casa.run(['/usr/bin/python', casa.HERE / 'terminal.py', folder, '-e', 'bash', '-c', '"$@"; echo; read -rsn1 -p "Pulsa una tecla para cerrar"', 'ejecutar', *what])

    def chosen(self):
        t = self.tab()
        text = t.text.textCursor().selectedText().replace('\u2029', '\n')
        return text or t.words()[:14000]

    def to_city(self, what):
        t = self.tab()
        if t and not casa.hub_call('Contar', f'{what}{" (" + t.path + ")" if t.path else ""}\n\n{self.chosen()}', ''):
            self.say('Ágora no contesta ahora mismo.')

    def explain(self):
        self.to_city('Explícame esto con palabras sencillas')

    def ask_rows(self):
        return [('Explícame esto', self.explain), ('Busca fallos', lambda: self.to_city('Busca fallos aquí y dime cómo arreglarlos')), ('Mejora la redacción', lambda: self.to_city('Mejora la redacción sin cambiar lo que dice'))]

    def more(self):
        t, c = self.tab(), conf()
        under(self.b_more, [('Abrir…', self.choose), ('Abrir del proyecto…', self.quick), ('Guardar como…', self.save_as), ('Imprimir…', self.paper if t else None), None, ('Buscar y cambiar…', lambda: self.seek.begin(True)), ('Ir a la línea…', self.to_line), None,
                            ('Guardar solo', lambda: conf(solo=not c['solo']), c['solo']), ('Partir las líneas largas', self.wrap, c['ajuste']), None, *self.ask_rows()[1:], None,
                            ('Enseñar en su carpeta', (lambda: casa.show_in_folder(t.path)) if t and t.path else None), ('Olvidar las versiones de este archivo…', self.forget if t and t.path else None)])

    def wrap(self):
        on = not conf()['ajuste']
        conf(ajuste=on)
        for w in self.shell.windows:
            for t in w.tabs():
                t.text.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth if on else QPlainTextEdit.LineWrapMode.NoWrap)

    def forget(self):
        t = self.tab()
        if ask(self, 'Olvidar las versiones', f'Se borran las de {t.name()}. El archivo no se toca. No se puede deshacer.', (), (('no', 'Cancelar', ''), ('si', 'Olvidar', 'danger'))) == 'si':
            motor.forget(t.path)
            self.old.fill()

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        for u in event.mimeData().urls()[:20]:
            if u.isLocalFile():
                self.open_path(u.toLocalFile())

    def dressed(self):
        super().dressed()
        for t in self.tabs():
            t.color.dress()
            t.painting = True
            t.color.rehighlight()
            t.painting = False
            t.text.mark()

    def state(self):
        rows = [t.path for t in self.tabs() if t.path]
        return {'titulo': self.windowTitle(), 'abre': rows} if rows else None

    def on_view(self):
        t = self.tab()
        if not t:
            return {}
        if t.path and motor.secret(t.path):
            return {'nada': 'Ese archivo lleva claves: no se mira.'}
        at = t.text.textCursor()
        return {'titulo': t.name(), 'sitio': t.path, 'texto': t.words(), 'seleccion': at.selectedText().replace('\u2029', '\n'), 'linea': at.blockNumber() + 1}

    def do(self, what):
        t, text = self.tab(), str(what.get('texto', ''))
        if what.get('op') != 'proponer' or not t or not text.strip():
            return '!Falta el texto que propones.'
        if t.path and motor.secret(t.path):
            return '!Ese archivo lleva claves: no se toca.'
        where = what.get('donde') if what.get('donde') in ('seleccion', 'todo', 'cursor') else 'seleccion' if t.text.textCursor().hasSelection() else 'todo'
        if where == 'seleccion' and not t.text.textCursor().hasSelection():
            return '!No hay nada elegido. Usa donde=todo con el texto entero, o donde=cursor para añadir.'
        return 'Propuesta a la vista. La persona decide si la acepta.' if self.offer.show_it(t, text[:600000], where, str(what.get('quien', ''))[:30]) else '!Eso es igual que lo que ya hay.'

    def leaving(self):
        self.shell.keep_loose()
        for t in self.tabs():
            t.later.stop()
            if t.path and t.dirty() and not self.done(t):
                return False
        return True


class Programa(casa.Programa):
    app_id, key, name = APP, 'editor', 'Editor'

    def open(self, what):
        w = next((w for w in reversed(self.windows)), None)
        first = w is None
        w = w or self.add(Ventana(self))
        if first:
            for row in casa.read_json(LOOSE, []):        # lo que dejaste escrito sin nombre
                if isinstance(row, dict) and row.get('texto'):
                    w.add(Hoja(w, '', row['texto'], None, str(row.get('ident') or '')))
        for item in what:
            path = QUrl(item).toLocalFile() if item.startswith('file:') else item
            m = re.fullmatch(r'(.+?):(\d+)(?::\d+)?', path)
            if m and not os.path.exists(path):
                w.open_path(m[1], int(m[2]))
            elif path:
                w.open_path(path)
        if not w.pile.count():
            w.add(Hoja(w))
        elif not first and not what:
            w.new()
        w.showNormal() if w.isMinimized() else None
        w.activateWindow()
        return w

    def keep_loose(self):
        rows = [{'ident': t.ident.lstrip('='), 'texto': t.words()} for w in self.windows for t in w.tabs() if not t.path and t.words().strip()]
        casa.write_json(LOOSE, rows)


if __name__ == '__main__':
    sys.exit(casa.start(Programa))
