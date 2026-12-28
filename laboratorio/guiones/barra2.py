from base import *
import vitral_escritorio as V,vitral
from PyQt6.QtCore import QEvent,QPointF,Qt
from PyQt6.QtGui import QMouseEvent
from PyQt6.QtWidgets import QApplication,QMenu
L=Qt.MouseButton.LeftButton;NB=Qt.MouseButton.NoButton
def ev(d,t,x,b,bs):
    p=QPointF(x,d.over+d.high/2);QApplication.sendEvent(d,QMouseEvent(t,p,QPointF(d.mapToGlobal(p.toPoint())),b,bs,Qt.KeyboardModifier.NoModifier))
def X(d,key):return next(d.left+x for k,x,_s in d.spots()[0] if d.items[k][0]==key)
def drag(d,key,x,mid=None,shot=None):
    a=X(d,key);ev(d,QEvent.Type.MouseMove,a,NB,NB);QTest.qWait(250);a=X(d,key);ev(d,QEvent.Type.MouseButtonPress,a,L,L)
    for i in range(1,13):
        ev(d,QEvent.Type.MouseMove,a+(x-a)*i/12,NB,L);QTest.qWait(18)
        if i==6 and mid:mid()
        if i==9 and shot:d.window().grab().save(shot)
    QTest.qWait(120);ev(d,QEvent.Type.MouseButtonRelease,x,L,NB);QTest.qWait(250);ev(d,QEvent.Type.Leave,0,NB,NB) if False else d.point(-1,None);QTest.qWait(400)
short=lambda d:' '.join(k.split(':')[-1].split('.')[-1][:9] if not k.startswith('raya') else '|' for k in d.names())
def puro(hub):
    d=['a','raya:1','apps','app:x','raya:2','t','u']
    r=V.relocated(d,[],'u','a','raya:1');print(r);print('nueva app',V.whole(d+[],['app:x']+[k for k in d if k!='app:x'])[:3],V.whole(['a','raya:1','app:x','app:z','raya:2','t'],['app:x','a','raya:1','raya:2','t']))
    R=vitral.Raya;row=lambda k:R(k) if 'raya' in k else (k,)
    print('sin líneas sueltas',[x[0] if x else '|' for x in V.arranged([row(k) for k in d],['raya:1','raya:2','a','apps','app:x','t','u'])])
def mueve(hub):
    V.settings().remove('orden');[ (setattr(w,'dock_mark',''),w.fill_dock()) for w in hub.windows]
    fired=[];hub.native.launch=lambda *a:fired.append(a)
    for n,w in enumerate(hub.windows):print(n,w.role,short(w.dock))
    a=hub.windows[0];b=hub.windows[-1];d=a.dock
    def mid():a.dock_mark='';a.fill_dock()
    drag(d,'ancla:org.nimbo.Correo' if any(i and 'Correo' in i[0] for i in d.items) else 'ancla:google-chrome',X(d,'agora')+30,mid,'/tmp/fotos/lleva.png');print('al principio',short(d),'pulsó',len(fired))
    drag(d,'sistema',X(d,'claude')+8);print('sistema a la izquierda',short(d))
    for w in hub.windows[1:]:print('la otra',short(w.dock))
    if b is not a:
        drag(b.dock,'estancias',X(b.dock,'agora')-20);print('en la otra',short(b.dock));print('y aquí',short(d));b.grab().save('/tmp/fotos/otra.png');s=[];b.dock.menu;k=b.dock.names().index('estancias');M=QMenu.exec;QMenu.exec=lambda m,*p:s.append([x.text() for x in m.actions()]);b.dock.fire(k);QMenu.exec=M;print('estancias abre',s[0][:3],s[0][-3:])
    print('guardado',V.order());a.grab().save('/tmp/fotos/barra.png')
    k=d.names().index('raya:1')-1;n=d.names()[k];d.nudge(k,1);QTest.qWait(400);print('paso',n,short(d))
    x=X(d,'agora');ev(d,QEvent.Type.MouseMove,x,NB,NB);QTest.qWait(200);hit=[];it=list(d.items[d.names().index('agora')]);it[4]=lambda:hit.append(1);d.items[d.names().index('agora')]=tuple(it);x=X(d,'agora');ev(d,QEvent.Type.MouseButtonPress,x,L,L);ev(d,QEvent.Type.MouseMove,x+5,NB,L);ev(d,QEvent.Type.MouseButtonRelease,x+5,L,NB);print('pulsar sigue',hit)
    drag(d,'taller',-300);print('fuera',short(d))
    d.reordered.emit([]);QTest.qWait(300);print('como al principio',short(d),V.order())
go([('',puro),('',mueve),('fin',lambda h:200)])
