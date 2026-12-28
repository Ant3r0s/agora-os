import base,os,subprocess,sys,time,threading
from pathlib import Path
from PyQt6.QtTest import QTest
from PyQt6.QtCore import QEvent,QObject
sys.path.insert(0,'/tmp/caja');import foto
import shutil;D=Path.home()/'Escritorio';shutil.rmtree(D,ignore_errors=True);D.mkdir()
for n in ('Facturas','Fotos de la boda','- Sin título - Completo'):(D/n).mkdir()
(D/'Lista de la compra.txt').write_text('pan')
APP="import sys;from PyQt6.QtWidgets import *;a=QApplication(['x']);a.setDesktopFileName('org.prueba.Uno');w=QLabel('hola');w.setWindowTitle('Uno');w.resize(400,300);w.show();a.exec()"
def bg(fn):
    t=threading.Thread(target=fn);t.start()
    while t.is_alive():QTest.qWait(5)
def va(h):
    T=QTest.qWait;w=h.windows[0];w.page('workspace');T(1200)
    from PyQt6.QtGui import QWheelEvent;from PyQt6.QtCore import QPointF,QPoint,Qt;from PyQt6.QtWidgets import QApplication
    g=w.pages['workspace'].port.icons;m=g.mesa;ic=next(iter(g.icons.values()))
    for o,dy,mod in ((m,120,2),(m,120,2),(ic,-120,2),(m,-120,0)):
        mod=Qt.KeyboardModifier.ControlModifier if mod else Qt.KeyboardModifier.NoModifier
        QApplication.sendEvent(o,QWheelEvent(QPointF(20,20),QPointF(o.mapToGlobal(QPoint(20,20))),QPoint(),QPoint(0,dy),Qt.MouseButton.NoButton,mod,Qt.ScrollPhase.NoScrollPhase,False));T(350);print('rueda',dy,g.shelf.data['tamano'])
    p=subprocess.Popen(['python3','-c',APP]);T(3500);d=w.dock
    print('abierta',d.low(),d.call.isActive());bg(lambda:foto.shot('1-abierta',w.output_name))
    k=next(iter(h.native.clients));h.native.minimize(k);T(1500);print('minimizada',d.low(),'aviso cada',d.call.interval(),d.call.isActive());bg(lambda:foto.shot('2-minimizada',w.output_name))
    f=w.glass.frames;n=[0];
    class E(QObject):
        def eventFilter(s,o,e):n[0]+=e.type()==QEvent.Type.Paint;return False
    e=E();d.installEventFilter(e);T(3000);print('pintados en reposo 3 s: barra',n[0],'vidrio',w.glass.frames-f)
    n[0]=0;c=time.process_time();d.remind();alt=[]
    for _ in range(14):T(80);alt.append(round(max(d.hops.values(),default=0),1))
    print('alturas',alt,'pintados',n[0],'vidrio',w.glass.frames-f,'cpu',round(time.process_time()-c,2),'s','parado',not d.hop.isActive())
    d.remind();T(270);bg(lambda:foto.shot('3-bote',w.output_name));T(1200)
    h.native.minimize(k) if False else h.bridge.Select(k);T(1500);print('de vuelta',d.low(),d.call.isActive())
    p.kill();T(1500)
    for s in ('normal','pequeno','grande'):w.pages['workspace'].port.icons.shelf.set('tamano',s);T(400);bg(lambda:foto.shot('4-'+s,w.output_name))
    return 50
base.go([('',va)])
