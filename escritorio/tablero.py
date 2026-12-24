"""A bounded responsive card board, with reflow and a saved layout per output."""
from PyQt6.QtCore import QRect, QSize, Qt, QTimer
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QWidget

COLUMNS=12
ROWS=24
GAP=8


def place(cards, preferred, pinned=None):
    """Keep the drop fixed and find nearby free cells for the other cards."""
    used=[0]*ROWS
    result={}
    if pinned:
        name,rect=pinned
        x,y,w,h=rect
        if min(x,y)<0 or x+w>COLUMNS or y+h>ROWS:
            return None
        result[name]=rect
        for row in range(y,y+h):
            used[row]|=((1<<w)-1)<<x
    remaining=[name for name in cards if name not in result]
    remaining.sort(key=lambda name: -cards[name][0]*cards[name][1])
    choices={}
    for name in remaining:
        w,h=cards[name]
        px,py,*_=preferred[name]
        choices[name]=sorted(((x,y,((1<<w)-1)<<x) for y in range(ROWS-h+1) for x in range(COLUMNS-w+1)),
                             key=lambda cell:abs(cell[0]-px)*2+abs(cell[1]-py))

    attempts=0
    def fill(index):
        nonlocal attempts
        if index==len(remaining):
            return True
        name=remaining[index]
        w,h=cards[name]
        for x,y,mask in choices[name]:
            if any(used[row]&mask for row in range(y,y+h)):
                continue
            attempts+=1
            if attempts>2400:
                return False
            for row in range(y,y+h):
                used[row]|=mask
            result[name]=(x,y,w,h)
            if fill(index+1):
                return True
            for row in range(y,y+h):
                used[row]^=mask
            del result[name]
        return False

    return result if fill(0) else None


class Board(QWidget):
    def __init__(self,parent=None,group='principal'):
        super().__init__(parent)
        self.group=group
        self.entries={}
        self.groups={}
        self.default={}
        self.rectangles={}
        self.preview={}
        self.resize_preview={}
        self.editor=None
        self.storage_key=None
        self.refresh_pending=False
        self.setMinimumSize(320,135)

    def sizeHint(self): return QSize(940,530)

    def add(self,name,widget,rect,group=''):
        self.entries[name]=widget
        self.groups[name]=group
        self.default[name]=tuple(rect)
        widget.setParent(self)
        widget.setProperty('habitatBoardCard',name)
        widget.setVisible(not group or group==self.group)

    def select(self,group):
        self.group=group
        for name,widget in self.entries.items():
            widget.setVisible(not self.groups[name] or self.groups[name]==group)
        self.storage_key=None
        self.refresh()
        if self.editor:
            self.editor.schedule()

    def attach(self,editor):
        self.editor=editor
        self.refresh()

    def scope_key(self):
        if not self.editor:
            return ''
        return self.editor.positions.key+'/tablero/'+self.group

    def minimum_units(self,name):
        widget=self.entries[name]
        hint=widget.minimumSizeHint().expandedTo(widget.minimumSize())
        return (max(2,min(COLUMNS,self.units(hint.width(),self.width(),COLUMNS))),
                max(3,min(ROWS,self.units(hint.height(),self.height(),ROWS))))

    @staticmethod
    def units(length,total,count):
        if total<=0:return count
        return -(-(max(0,length)+GAP)*count//(total+GAP))

    def widths(self,names,pref):
        result={}
        for name in names:
            mw,mh=self.minimum_units(name)
            _,_,w,h=pref[name]
            result[name]=(max(mw,w),max(mh,h))
        return result

    def refresh(self):
        if self.width()<320 or self.height()<135:
            return
        names=[key for key,group in self.groups.items() if not group or group==self.group]
        if not names:
            return
        defaults={n:self.default[n] for n in names}
        key=self.scope_key()
        if key!=self.storage_key:
            self.storage_key=key
            raw=self.editor.settings.value(key,{}) if key else {}
            self.rectangles={name:tuple(raw.get(name,defaults[name])) if isinstance(raw,dict) and self.valid(raw.get(name)) else defaults[name] for name in names}
        preferred={name:self.rectangles.get(name,defaults[name]) for name in names}
        current=place(self.widths(names,preferred),preferred)
        if current is None:
            current=place(self.widths(names,defaults),defaults)
        if current is None:
            # Compact defaults still display when shrinking a live screen during an output change.
            current=defaults
        self.apply_geometry(current)

    @staticmethod
    def valid(rect):
        return isinstance(rect,(tuple,list)) and len(rect)==4 and all(isinstance(n,int) and 0<=n<=ROWS for n in rect) and rect[2]>0 and rect[3]>0 and rect[0]+rect[2]<=COLUMNS and rect[1]+rect[3]<=ROWS

    def box(self,rect):
        x,y,w,h=rect
        x1=x*(self.width()+GAP)//COLUMNS
        x2=(x+w)*(self.width()+GAP)//COLUMNS-GAP
        y1=y*(self.height()+GAP)//ROWS
        y2=(y+h)*(self.height()+GAP)//ROWS-GAP
        return QRect(x1,y1,max(1,x2-x1),max(1,y2-y1))

    def apply_geometry(self,rectangles):
        self.shown=rectangles.copy()
        for name,rect in rectangles.items():
            self.entries[name].setGeometry(self.box(rect))

    def propose(self,card,position,width=None,height=None,origin=None):
        name=card.property('habitatBoardCard')
        shown=getattr(self,'shown',{})
        if name not in shown:
            return {}
        x,y,w,h=shown[name]
        if origin is not None:
            x,y=origin
        point=self.mapFromGlobal(position) if position else None
        if point is not None:
            if not self.rect().adjusted(-10,-10,10,10).contains(point):
                return {}
            # Anchor the top-right handle at the cursor on the chosen grid row.
            x=round(point.x()*COLUMNS/max(1,self.width())-w+.19)
            y=round(point.y()*ROWS/max(1,self.height())-.25)
        mw,mh=self.minimum_units(name)
        w=max(mw,min(COLUMNS,width if width is not None else w))
        h=max(mh,min(ROWS,height if height is not None else h))
        x=max(0,min(COLUMNS-w,x));y=max(0,min(ROWS-h,y))
        # During a drag use pre-drag rectangles so the other cards don't continually drift.
        preferred=self.preview or self.shown
        sizes={ident:(r[2],r[3]) for ident,r in preferred.items()}
        current=place(sizes,preferred,(name,(x,y,w,h)))
        return current or {}

    def begin(self):
        self.preview=getattr(self,'shown',{}).copy()
        self.update()

    def track(self,card,point):
        if not self.preview:
            self.begin()
        proposal=self.propose(card,point)
        if proposal:
            self.apply_geometry(proposal)
        else:
            self.apply_geometry(self.preview)

    def end(self,card,point):
        proposal=self.propose(card,point)
        if proposal:
            self.commit(proposal)
        else:
            self.refresh()
            if self.editor:
                self.editor.screen.toast('Esa posición no cabe','Prueba otro hueco o reduce el tamaño de la tarjeta.')
        self.preview={}
        self.update()

    def commit(self,result):
        self.rectangles.update(result)
        self.apply_geometry(result)
        if self.editor and self.scope_key():
            self.editor.settings.setValue(self.scope_key(),{n:list(r) for n,r in self.rectangles.items()})
            self.editor.settings.sync()

    def resize_to(self,card,size):
        name=card.property('habitatBoardCard')
        x,y,_,_=self.shown[name]
        width=self.units(size.width(),self.width(),COLUMNS)
        height=self.units(size.height(),self.height(),ROWS)
        self.resize_preview=self.propose(card,None,width,height,(x,y))
        if self.resize_preview:
            self.apply_geometry(self.resize_preview)

    def resize_done(self):
        if self.resize_preview:
            self.commit(self.resize_preview)
        self.resize_preview={}

    def reset_one(self,card):
        name=card.property('habitatBoardCard')
        x,y,w,h=self.default[name]
        result=self.propose(card,None,w,h,(x,y))
        if result:self.commit(result)

    def reset_board(self):
        if self.editor and self.scope_key():
            self.editor.settings.remove(self.scope_key())
        self.storage_key=None
        self.refresh()

    def paintEvent(self,event):
        super().paintEvent(event)
        if not self.preview:
            return
        painter=QPainter(self)
        dark=bool(self.editor and self.editor.screen.hub.legacy)
        color=QColor('#d2a27a' if dark else '#65907f')
        color.setAlpha(110)
        painter.setPen(QPen(color,1,Qt.PenStyle.DotLine))
        for column in range(1,COLUMNS):
            x=column*(self.width()+GAP)//COLUMNS-GAP//2
            painter.drawLine(x,0,x,self.height())
        for row in range(1,ROWS):
            y=row*(self.height()+GAP)//ROWS-GAP//2
            painter.drawLine(0,y,self.width(),y)
        painter.end()

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.refresh()
