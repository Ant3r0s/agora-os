"""Layout preferences scoped to the monitor and the active Ágora OS room."""
from PyQt6 import sip
from PyQt6.QtCore import QEvent, QObject, QSettings, QSize, Qt, QTimer
from PyQt6.QtWidgets import QAbstractScrollArea, QComboBox, QLabel, QMenu, QPushButton, QSizePolicy, QSplitter, QTabWidget, QToolButton, QWidget

from colocar import Mover, Positions
from tablero import Board


class Grip(QToolButton):
    def __init__(self, card, editor):
        super().__init__(card)
        self.card, self.editor = card, editor
        self.origin = None
        self.setText('◢')
        self.setObjectName('habitatGrip')
        self.setAccessibleName('Tamaño de '+editor.label(card))
        self.setToolTip('Arrastra para cambiar el tamaño. Flechas para afinar, doble clic para restaurar.')
        self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        self.setFixedSize(24, 24)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.move_corner()

    def move_corner(self):
        self.move(max(0, self.card.width()-self.width()-1), max(0, self.card.height()-self.height()-1))
        self.raise_()

    def mousePressEvent(self, event):
        if event.button()==Qt.MouseButton.LeftButton:
            self.origin = event.globalPosition().toPoint()
            self.start_size = self.card.size()
            self.before = self.editor.snapshot(self.card)
            self.setFocus()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.origin is not None:
            delta = event.globalPosition().toPoint()-self.origin
            self.editor.apply(self.card, self.start_size+QSize(delta.x(),delta.y()))
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self.origin is not None and event.button()==Qt.MouseButton.LeftButton:
            self.origin = None
            self.editor.finish(self.card,self.before)
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        self.origin = None
        self.editor.reset_card(self.card)
        event.accept()

    def keyPressEvent(self,event):
        step=24 if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else 8
        delta={Qt.Key.Key_Left:(-step,0),Qt.Key.Key_Right:(step,0),
               Qt.Key.Key_Up:(0,-step),Qt.Key.Key_Down:(0,step)}.get(event.key())
        if delta:
            self.editor.resize_card(self.card,self.card.size()+QSize(*delta))
            event.accept()
        elif event.key() in (Qt.Key.Key_Delete,Qt.Key.Key_Backspace):
            self.editor.reset_card(self.card)
            event.accept()
        else:
            super().keyPressEvent(event)

    def contextMenuEvent(self,event):
        menu=QMenu(self)
        for label,factor in [('Compacta',.88),('Ancha',1.18),('Alta',1.20)]:
            if label=='Compacta':
                size=self.card.size()*factor
            elif label=='Ancha':
                size=QSize(round(self.card.width()*factor),self.card.height())
            else:
                size=QSize(self.card.width(),round(self.card.height()*factor))
            menu.addAction(label,lambda checked=False,value=size:self.editor.resize_card(self.card,value))
        menu.addSeparator()
        menu.addAction('Restaurar esta tarjeta',lambda:self.editor.reset_card(self.card))
        menu.exec(event.globalPos())


class Editor(QObject):
    def __init__(self, screen, settings=None):
        super().__init__(screen)
        self.screen=screen
        self.settings=settings if settings is not None else QSettings('AgoraIA','Tarjetas')
        self.cards={}
        self.splitters={}
        self.active=False
        self.pending=False
        self.root=None
        self.prefix=''
        self._watched=set()
        self.positions=Positions(self)

    def current(self):
        widget=self.screen.stack.currentWidget()
        key=next((k for k,p in self.screen.pages.items() if p is widget),'')
        if key=='legacy' and hasattr(widget,'tabs'):
            tab=widget.current()
            return widget.tabs[tab][1],key+'/'+tab
        return widget,key

    @staticmethod
    def label(card):
        named=card.property('habitatSizeKey')
        if named:
            return named
        if isinstance(card,QPushButton):
            return card.text().splitlines()[0]
        return card.property('habitatSizeKey') or next(
            (label.text().strip() for label in card.findChildren(QLabel)
             if label.text().strip() and not label.text().strip().startswith('<')), 'Panel'
        )

    def scope(self):
        return 'v1/'+self.screen.output_name+'/'+('legacy' if self.screen.here()=='legacy' else 'normal')+'/'

    def toggle(self):
        self.active=not self.active
        self.screen.edit_cards.setChecked(self.active)
        self.screen.edit_cards.setText('Terminar ajuste' if self.active else 'Ajustar tarjetas')
        self.positions.highlight.hide()
        self.scan()
        if self.active:
            self.screen.toast('Ajustar tarjetas','Arrastra ✥ para mover y ◢ para cambiar el tamaño. También puedes usar las flechas.')

    def schedule(self):
        if not self.pending:
            self.pending=True
            QTimer.singleShot(0,self.scan)

    def scan(self):
        self.pending=False
        root, key=self.current()
        self.root=root
        self.prefix=self.scope()+key+'/'
        for card,record in tuple(self.cards.items()):
            if sip.isdeleted(card):
                del self.cards[card]
            else:
                record['grip'].hide()
                record['mover'].hide()
        if root is None:
            return
        self.watch(root)
        for container in root.findChildren(QAbstractScrollArea):
            self.watch(container.widget() if hasattr(container,'widget') else None)
        for tabs in root.findChildren(QTabWidget):
            self.watch(tabs)
        for selector in root.findChildren(QComboBox):
            if selector.objectName()=='habitatLayoutSelector':
                self.watch(selector)
        for board in root.findChildren(Board):
            board.attach(self)
        counts={}
        for widget in root.findChildren(QWidget):
            kind=widget.objectName()
            if not isinstance(widget.parentWidget(),Board) and kind not in ('card','habitatGlass','habitatMain','habitatTile','habitatPanel','habitatSummary'):
                continue
            if widget.layout() is None and not isinstance(widget,QPushButton) and not widget.property('habitatSizeKey') and not isinstance(widget.parentWidget(),Board):
                continue
            label=self.label(widget).replace('/','-')[:80]
            previous=self.cards.get(widget)
            if previous and previous['key'].startswith(self.prefix+'tarjeta/'):
                key=previous['key']
            else:
                counts[label]=counts.get(label,0)+1
                key=self.prefix+'tarjeta/'+label+'-'+str(counts[label])
                occupied={r['key'] for w,r in self.cards.items() if not sip.isdeleted(w)}
                while key in occupied:
                    counts[label]+=1
                    key=self.prefix+'tarjeta/'+label+'-'+str(counts[label])
            if previous and previous['key']!=key:
                self.restore(widget,(previous['min'],previous['max'],previous['policy']))
                previous['grip'].deleteLater()
                previous['mover'].deleteLater()
                del self.cards[widget]
            if widget not in self.cards:
                record={'key':key,'min':widget.minimumSize(),'max':widget.maximumSize(),'policy':widget.sizePolicy(),
                        'grip':Grip(widget,self),'mover':Mover(widget,self)}
                self.cards[widget]=record
                widget.installEventFilter(self)
                size=self.settings.value(key,QSize(),type=QSize)
                if size.isValid() and not size.isEmpty() and not isinstance(widget.parentWidget(),Board):
                    self.apply(widget,size)
            grip=self.cards[widget]['grip']
            grip.setVisible(self.active and widget.isVisibleTo(root))
            grip.move_corner()
            mover=self.cards[widget]['mover']
            mover.setVisible(self.active and widget.isVisibleTo(root))
            mover.place()
        self.positions.sync()
        for index,splitter in enumerate(root.findChildren(QSplitter)):
            if splitter in self.splitters:
                continue
            key=self.prefix+f'divisor/{index}'
            self.splitters[splitter]=(key, splitter.sizes())
            splitter.setChildrenCollapsible(False)
            if self.settings.contains(key):
                sizes=self.settings.value(key,type=list)
                if len(sizes)==splitter.count():
                    splitter.setSizes([int(x) for x in sizes])
            splitter.splitterMoved.connect(lambda pos,i,s=splitter,k=key:self.settings.setValue(k,s.sizes()))
        for splitter in tuple(self.splitters):
            if sip.isdeleted(splitter):
                del self.splitters[splitter]

    def watch(self,widget):
        if widget is None or widget in self._watched:
            return
        self._watched.add(widget)
        widget.installEventFilter(self)
        widget.destroyed.connect(lambda _=None,w=widget:self._watched.discard(w))
        if isinstance(widget,QTabWidget):
            widget.currentChanged.connect(self.schedule)
        elif isinstance(widget,QComboBox):
            widget.currentIndexChanged.connect(self.selector_changed)

    def selector_changed(self,*_):
        self.positions.slots.pop(self.positions.key,None)
        self.schedule()

    def eventFilter(self,obj,event):
        if obj in self.cards and event.type() in (QEvent.Type.Resize,QEvent.Type.Show):
            self.cards[obj]['grip'].move_corner()
            self.cards[obj]['mover'].place()
        if event.type() in (QEvent.Type.ChildAdded,QEvent.Type.ChildRemoved,QEvent.Type.ShowToParent) and obj in self._watched:
            self.schedule()
        return False

    @staticmethod
    def snapshot(card):
        return card.minimumSize(),card.maximumSize(),card.sizePolicy()

    @staticmethod
    def restore(card,snapshot):
        low,high,policy=snapshot
        card.setMinimumSize(0,0)
        card.setMaximumSize(high)
        card.setMinimumSize(low)
        card.setSizePolicy(policy)
        card.updateGeometry()

    def apply(self,card,size):
        board=card.parentWidget()
        if isinstance(board,Board):
            board.resize_to(card,size)
            return
        record=self.cards[card]
        hint=card.minimumSizeHint().expandedTo(record['min'])
        root=self.root
        limit=QSize(max(160,self.screen.stack.width()-12),max(120,self.screen.stack.height()-12))
        wanted=size.boundedTo(limit).expandedTo(hint)
        card.setMinimumSize(0,0)
        card.setMaximumSize(wanted)
        card.setMinimumSize(wanted)
        card.setSizePolicy(QSizePolicy.Policy.Fixed,QSizePolicy.Policy.Fixed)
        card.updateGeometry()

    def finish(self,card,before):
        board=card.parentWidget()
        if isinstance(board,Board):
            board.resize_done()
            return
        record=self.cards[card]
        def save():
            if sip.isdeleted(card):
                return
            host=self.screen.dashboard if hasattr(self.screen,'dashboard') else None
            if host and self.root is host and hasattr(host,'verticalScrollBar') and (host.verticalScrollBar().maximum()>0 or host.horizontalScrollBar().maximum()>0):
                self.restore(card,before)
                self.screen.toast('Tamaño ajustado','La tarjeta no cabe con ese tamaño. Prueba un ajuste menor.')
            else:
                self.settings.setValue(record['key'],card.minimumSize())
                self.settings.sync()
        QTimer.singleShot(0,save)

    def resize_card(self,card,size):
        before=self.snapshot(card)
        self.apply(card,size)
        self.finish(card,before)

    def reset_card(self,card):
        board=card.parentWidget()
        if isinstance(board,Board):
            board.reset_one(card)
            return
        record=self.cards[card]
        self.restore(card,(record['min'],record['max'],record['policy']))
        self.settings.remove(record['key'])
        self.settings.sync()

    def reset_room(self):
        for card,record in tuple(self.cards.items()):
            if not sip.isdeleted(card) and record['key'].startswith(self.prefix):
                self.reset_card(card)
        for splitter,(key,sizes) in tuple(self.splitters.items()):
            if not sip.isdeleted(splitter) and key.startswith(self.prefix):
                splitter.setSizes(sizes)
        self.settings.remove(self.prefix+'tarjeta')
        self.settings.remove(self.prefix+'divisor')
        self.reset_positions()
        self.settings.sync()
        self.screen.toast('Diseño restaurado','Se han restaurado las tarjetas de esta vista y pantalla.')

    def reset_positions(self):
        self.positions.reset()
        if self.root is not None:
            for board in self.root.findChildren(Board):
                board.reset_board()
