"""Reorder existing Qt panels in the slots of their responsive layout."""
from PyQt6 import sip
from tablero import Board
from PyQt6.QtCore import QPoint, QRect, Qt, QTimer
from PyQt6.QtWidgets import QComboBox, QMenu, QRubberBand, QSplitter, QToolButton, QWidget


class Mover(QToolButton):
    def __init__(self, card, editor):
        super().__init__(card)
        self.card=card
        self.editor=editor
        self.dragging=False
        self.setText('✥')
        self.setObjectName('habitatGrip')
        self.setAccessibleName('Mover '+editor.label(card))
        self.setToolTip('Arrastra sobre otra tarjeta para intercambiar posiciones. Clic derecho para elegir el destino.')
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setFixedSize(24,24)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.place()

    def place(self):
        self.move(max(0,self.card.width()-self.width()-1),1)
        self.raise_()

    def mousePressEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton:
            self.dragging=True
            board=self.card.parentWidget()
            if isinstance(board,Board):board.begin()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.setFocus()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self,event):
        if self.dragging:
            self.editor.positions.mark(self.card,event.globalPosition().toPoint())
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self,event):
        if self.dragging and event.button()==Qt.MouseButton.LeftButton:
            self.dragging=False
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            self.editor.positions.drop(self.card,event.globalPosition().toPoint())
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def keyPressEvent(self,event):
        directions={Qt.Key.Key_Left:(-1,0),Qt.Key.Key_Right:(1,0),Qt.Key.Key_Up:(0,-1),Qt.Key.Key_Down:(0,1)}
        if event.key() in directions:
            self.editor.positions.step(self.card,*directions[event.key()])
            event.accept()
        else:
            super().keyPressEvent(event)

    def contextMenuEvent(self,event):
        menu=QMenu(self)
        for card in self.editor.positions.destinations(self.card):
            menu.addAction(self.editor.label(card),lambda checked=False,c=card:self.editor.positions.move(self.card,c))
        if not menu.actions():
            menu.addAction('Ningún destino en esta vista').setEnabled(False)
        menu.exec(event.globalPos())


def find_layout(layout,widget):
    if layout is None:
        return None
    if layout.indexOf(widget)>=0:
        return layout
    for index in range(layout.count()):
        nested=layout.itemAt(index).layout()
        if nested is not None:
            result=find_layout(nested,widget)
            if result is not None:
                return result
    return None


class Positions:
    def __init__(self,editor):
        self.editor=editor
        self.settings=editor.settings
        self.slots={}
        self.pending=False
        self.highlight=QRubberBand(QRubberBand.Shape.Rectangle,editor.screen)
        self.highlight.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    @property
    def key(self):
        screen=self.editor.screen
        count=len(getattr(screen.hub,'windows',()))
        topology='dual' if getattr(screen.hub,'dual',count>1) else 'solo'
        root=self.editor.root
        selector=root.findChild(QComboBox,'habitatLayoutSelector') if root is not None else None
        flavor='/vista-'+str(selector.currentIndex()) if selector else ''
        return self.editor.prefix+'distribucion/'+topology+flavor

    def cards(self):
        return {entry['key']:card for card,entry in self.editor.cards.items()
                if not sip.isdeleted(card) and entry['key'].startswith(self.editor.prefix)}

    @staticmethod
    def slot(card):
        parent=card.parentWidget()
        if parent is None:
            return None
        if isinstance(parent,QSplitter):
            return parent
        return find_layout(parent.layout(),card)

    def compatible(self,a,b):
        if isinstance(a.parentWidget(),Board) or isinstance(b.parentWidget(),Board):
            return a is not b and a.parentWidget() is b.parentWidget()
        if a is b or a.isAncestorOf(b) or b.isAncestorOf(a):
            return False
        x,y=self.slot(a),self.slot(b)
        if isinstance(x,QSplitter) or isinstance(y,QSplitter):
            return isinstance(x,QSplitter) and x is y
        return x is not None and y is not None and (x is y or a.parentWidget() is b.parentWidget())

    def destinations(self,card):
        return [other for other in self.cards().values() if other.isVisible() and self.compatible(card,other)]

    def at(self,card,point):
        choices=[w for w in self.destinations(card) if QRect(w.mapToGlobal(QPoint()),w.size()).contains(point)]
        return min(choices,key=lambda w:w.width()*w.height(),default=None)

    def mark(self,card,point):
        board=card.parentWidget()
        if isinstance(board,Board):
            board.track(card,point)
            return
        target=self.at(card,point)
        if target is None:
            self.highlight.hide()
            return
        origin=self.editor.screen.mapFromGlobal(target.mapToGlobal(QPoint()))
        self.highlight.setGeometry(QRect(origin,target.size()).adjusted(2,2,-2,-2))
        self.highlight.show()
        self.highlight.raise_()

    def drop(self,card,point):
        board=card.parentWidget()
        if isinstance(board,Board):
            board.end(card,point)
            return
        self.highlight.hide()
        target=self.at(card,point)
        if target is not None:
            self.move(card,target)

    def step(self,card,dx,dy):
        board=card.parentWidget()
        if isinstance(board,Board):
            x,y,_,_=board.shown[card.property("habitatBoardCard")]
            result=board.propose(card,None,origin=(x+dx,y+dy))
            if result:board.commit(result)
            return
        origin=card.mapToGlobal(card.rect().center())
        def rank(other):
            delta=other.mapToGlobal(other.rect().center())-origin
            lead=dx*delta.x()+dy*delta.y()
            cross=abs(dx*delta.y()+dy*delta.x())
            return lead+2*cross if lead>0 else float('inf')
        target=min(self.destinations(card),key=rank,default=None)
        if target is not None and rank(target)<float('inf'):
            self.move(card,target)

    def swap(self,a,b):
        if isinstance(a.parentWidget(),Board):
            return False
        if not self.compatible(a,b):
            return False
        first,second=self.slot(a),self.slot(b)
        if isinstance(first,QSplitter):
            i,j=first.indexOf(a),first.indexOf(b)
            if i>j:
                i,j,a,b=j,i,b,a
            sizes=first.sizes()
            first.insertWidget(i,b)
            first.insertWidget(j,a)
            first.setSizes(sizes)
        else:
            marker=QWidget(a.parentWidget())
            first.replaceWidget(a,marker,Qt.FindChildOption.FindDirectChildrenOnly)
            second.replaceWidget(b,a,Qt.FindChildOption.FindDirectChildrenOnly)
            first.replaceWidget(marker,b,Qt.FindChildOption.FindDirectChildrenOnly)
            marker.deleteLater()
            first.activate()
            if second is not first:
                second.activate()
        return True

    def move(self,a,b):
        board=a.parentWidget()
        if isinstance(board,Board) and b.parentWidget() is board:
            x,y,_,_=board.shown[b.property("habitatBoardCard")]
            result=board.propose(a,None,origin=(x,y))
            if result:board.commit(result)
            return
        if self.pending or not self.swap(a,b):
            return
        self.pending=True
        scope=self.key
        ia,ib=(self.editor.cards[x]['key'] for x in (a,b))
        order=self.slots.setdefault(scope,{})
        order.setdefault(ia,ia)
        order.setdefault(ib,ib)
        order[ia],order[ib]=order[ib],order[ia]

        def validate():
            self.pending=False
            if sip.isdeleted(a) or sip.isdeleted(b):
                return
            screen=self.editor.screen
            dashboard=getattr(screen,'dashboard',None)
            if screen.compact and self.editor.root is dashboard and dashboard and hasattr(dashboard,'verticalScrollBar') and (
                dashboard.verticalScrollBar().maximum()>0 or dashboard.horizontalScrollBar().maximum()>0
            ):
                self.swap(a,b)
                order[ia],order[ib]=order[ib],order[ia]
                screen.toast('La tarjeta no cabe','Prueba con otra posición o reduce el tamaño de la tarjeta.')
                return
            self.settings.setValue(scope,order)
            self.settings.sync()
        QTimer.singleShot(0,validate)

    def sync(self):
        scope=self.key
        if scope in self.slots:
            return
        by_key=self.cards()
        saved=self.settings.value(scope,{})
        if not isinstance(saved,dict):
            saved={}
        result={key:key for key in by_key}
        for key,want in saved.items():
            if key not in by_key or want not in by_key or result[key]==want:
                continue
            other=next((k for k,v in result.items() if v==want),None)
            if other and self.swap(by_key[key],by_key[other]):
                result[key],result[other]=result[other],result[key]
        self.slots[scope]=result

    def reset(self):
        scope=self.key
        result=self.slots.get(scope,{})
        by_key=self.cards()
        for key,current in tuple(result.items()):
            if result[key]==key:
                continue
            other=next((k for k,v in result.items() if v==key),None)
            if other in by_key and key in by_key and self.swap(by_key[key],by_key[other]):
                result[key],result[other]=result[other],result[key]
        self.settings.remove(scope)
        self.settings.sync()
