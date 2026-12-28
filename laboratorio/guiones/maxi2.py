import sys;sys.path.insert(0,'/tmp/caja')
import faulthandler;faulthandler.dump_traceback_later(40,exit=True)
import functools;print=functools.partial(print,flush=True)
import base,os,json,subprocess,time
from pathlib import Path
H=Path.home();S=H/'.local/state/nimbo/propios.json';S.parent.mkdir(parents=True,exist_ok=True);S.write_text('{"puestos":true,"antes":{}}')
real=subprocess.Popen
class P(real):
    def __init__(s,a,*k,**w):
        if isinstance(a,list) and a[:1]==['systemd-run']:a=a[5:]
        super().__init__(a,*k,**w)
subprocess.Popen=P
(H/'.config/nimbo').mkdir(parents=True,exist_ok=True);(H/'.config/nimbo/extras.json').write_text('{"habitantes":true}')
import centro
from bridge import run
from PyQt6.QtTest import QTest
from PyQt6.QtCore import QEvent
def until(fn,n=8,what=''):
    t=time.time()
    while time.time()-t<n:
        QTest.qWait(100)
        if fn():return True
    print('  NO LLEGA',what,flush=True);return False
def kw():return run("return workspace.windowList().map(w=>[String(w.caption).slice(0,30),String(w.desktopFileName),String(w.resourceClass),w.layer,[w.frameGeometry.x,w.frameGeometry.y,w.frameGeometry.width,w.frameGeometry.height],w.maximizeMode,w.keepAbove,w.minimized,w.active,w.normalWindow,w.output?w.output.name:'']);")
def tell(t):
    print(t)
    for r in kw():print('   ',r)
    sys.stdout.flush()
def app(h,w,d):
    n=h.native;c=len(n.clients)
    n.launch({'id':'org.nimbo.Archivos.desktop','name':'A','any_new':True,'argv':['/usr/bin/python',str(centro.HERE/'archivos.py'),'--montar',json.dumps([{'tabs':[str(d)],'at':0}])]},w);until(lambda:len(n.clients)==c+1,14,'abrir')
def rows(h):return {r['id']:r for r in __import__('espacios').native_info()}
def start(h):
    for w in h.windows:app(h,w,H)
    app(h,h.windows[0],'/usr/share');w=h.windows[0];w.pages['workspace'].spread();QTest.qWait(1200);tell('abiertas');return 200
def big(h):
    global K
    w=h.windows[0];K=w.pages['workspace'].current_id();h.native.maximize(K);until(lambda:w.covered()==K,what='maximizar');QTest.qWait(900);tell('maximizada')
    print('hilo',w.asoma and (w.asoma.line.isVisible(),w.asoma.dead),'las otras pantallas',[(x.output_name,x.covered()) for x in h.windows]);h.share_city();print('repisas',json.loads((centro.R/'nimbo-ciudad.json').read_text())['repisas']);return 300

from raton import Raton
from PyQt6.QtWidgets import QApplication
def hand(h):
    global R
    R=Raton();w=h.windows[0];a=w.asoma;g=w.sc.geometry();W,B=g.width(),g.height();go=lambda x,y:R.go(x,y,QTest.qWait)
    go(W/2,B/2);print('en medio',R.at(),'sale',a.shown);go(W/2,B+40);print('en el borde',R.at());until(lambda:a.shown,2,'sale con el ratón');QTest.qWait(400)
    dock=a.frame.bar;off=B-a.pane.height();spot=lambda key:next((dock.left+x,off+dock.y()+dock.over+dock.high/2) for k,x,_s in dock.spots()[0] if dock.items[k][0].endswith(key))
    x,y=spot('ciudad');go(x,y);QTest.qWait(1200);print('encima se queda',a.shown,'señala',dock.items[dock.index][1] if dock.index>=0 else None);a.pane.grab().save('/tmp/fotos/barra-encima.png')
    from PyQt6.QtCore import QTimer
    def look():m=QApplication.activePopupWidget();print('menú',bool(m),m and [x.text() for x in m.actions()][:3])
    QTimer.singleShot(700,look);QTimer.singleShot(800,lambda:go(60,300));QTimer.singleShot(2300,lambda:print('con el menú abierto se queda',a.shown));QTimer.singleShot(2400,R.click)
    QTimer.singleShot(3300,lambda:(m:=QApplication.activePopupWidget()) and (print('EL MENÚ NO SE CERRÓ'),m.close()))
    R.click(True);QTest.qWait(3500)
    until(lambda:not a.shown,3,'irse');print('sigue maximizada',w.covered()==K,'foco',[r[0] for r in kw() if r[8]])
    go(300,B+40);until(lambda:a.shown,2,'sale desde un lado');QTest.qWait(1200);print('en el borde, a un lado, se queda',a.shown);go(300,B-60);R.click();until(lambda:not a.shown,3,'irse 2')
    go(W/2,B+40);until(lambda:a.shown,2,'otra vez');QTest.qWait(400);b=a.frame.back;c=b.mapTo(a.pane,b.rect().center());go(c.x(),off+c.y());R.click();until(lambda:not w.covered(),4,'Restaurar con el ratón');QTest.qWait(800);print('restaurada',not a.shown,not a.line.isVisible());r=rows(h)[K];print('en su hueco',h.native.fits(r['rect'],h.native.tiles[w.output_name][K]))
    f,_h=w.pages['workspace'].frames()[K];p=w.pages['workspace'].port.mapTo(w,f.topLeft());go(p.x()+160,p.y()+14);R.click();QTest.qWait(90);R.click();until(lambda:w.covered()==K,4,'doble clic en la cabecera');print('doble clic',w.covered()==K);QTest.qWait(700)
    go(W/2,B+40);until(lambda:a.shown,2,'y otra');QTest.qWait(400);x,y=spot('apps');go(x,y);R.click();until(lambda:w.here()=='apps' and not w.covered() and not a.shown,4,'abrir aplicaciones');print('página',w.here());QTest.qWait(800);return 200
base.go([('',lambda h:1500),('',start),('',big),('',hand)],300)
