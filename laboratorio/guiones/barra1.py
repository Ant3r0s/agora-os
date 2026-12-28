from base import *
def st(h,n):
    w=h.windows[0];print(n,'| izquierda',w.pill_fold.open,w.pill.width(),'derecha',w.strip_fold.open,w.system_strip.width(),'página',w.here(),flush=True)
def tap(x,p=None):
    p=p or QPoint(x.width()//2,x.height()//2);QTest.mouseClick(x,Qt.MouseButton.LeftButton,pos=p)
def a(h):st(h,'recogidas');return 200
def b(h):tap(h.windows[0].systemclock);QTest.qWait(400);st(h,'toco la hora');return 100
def c(h):tap(h.windows[0].pages['workspace'].port,QPoint(300,300));QTest.qWait(500);st(h,'toco fuera');return 100
def d(h):
    w=h.windows[0];w.pill_press(QMouseEvent(QEvent.Type.MouseButtonPress,QPointF(18,18),QPointF(18,18),Qt.MouseButton.LeftButton,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier));QTest.qWait(400);st(h,'toco el sello');return 100
def e(h):
    w=h.windows[0];QCursor.setPos(700,500) if 0 else None;tap(w.brandname);QTest.qWait(900);st(h,'toco Ágora');return 100
def f(h):
    w=h.windows[0];w.pill_fold.busy=lambda:False;QTest.qWait(7200);st(h,'al rato');return 100
def g(h):
    w=h.windows[0];tap(w.brandname);QTest.qWait(700);st(h,'Ágora otra vez');tap(w.systemclock);QTest.qWait(300);tap(w.systemclock);QTest.qWait(900);st(h,'hora dos veces');return 100
def i(h):
    w=h.windows[0];w.page('workspace');tap(w.systemclock);QTest.qWait(300);w.strip_fold.busy=lambda:False
    from PyQt6.QtWidgets import QMenu
    m=QMenu(w);m.addAction('x');m.popup(QPoint(600,200));QTest.qWait(300);print('con menú',bool(QApplication.activePopupWidget()),w.strip_fold.open);m.close();QTest.qWait(7000);st(h,'fin');return 100
go([('r1',a),('r2',b),('r3',c),('r4',d),('r5',e),('r6',f),('r7',g),('r8',i)],200)
