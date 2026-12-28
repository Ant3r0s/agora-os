"""El hueco: arrastrar los bordes de verdad con el ratón y medir. P=dos para dos pantallas."""
import base,os,subprocess,sys,time,threading,json
from pathlib import Path
from PyQt6.QtTest import QTest
from PyQt6.QtCore import QPoint
sys.path.insert(0,'/tmp/caja');import foto
from raton import Raton
T=QTest.qWait
def opened(h,n=1):
    for _ in range(120):
        if len(h.native.clients)>=n and any(w.pages['workspace'].edges for w in h.windows if 'workspace' in w.pages):break
        T(100)
    T(900)
(Path.home()/'.config/nimbo/hueco.json').unlink(missing_ok=True)
APP="import sys;from PyQt6.QtWidgets import *;a=QApplication(['x']);a.setDesktopFileName('org.prueba.%s');w=QTextEdit('hola %s '*200);w.setWindowTitle('%s');w.resize(400,300);w.show();a.exec()"
def bg(fn):
    t=threading.Thread(target=fn);t.start()
    while t.is_alive():T(5)
def real(h):return {r['id']:[int(x) for x in r['rect']] for r in __import__('espacios').native_info()}
def tell(h,w,n):
    v=w.pages['workspace'];d=w.dock;k=v.current_id();r=real(h).get(k);t=h.native.tiles[w.output_name].get(k)
    ok=r and t and h.native.fits(r,t)
    print(f'{n:26} hueco',[round(x,2) for x in w.slim],'barra',d.high,'icono',d.base,'sello',w.pill.height(),'hora',w.system_strip.height(),'| ventana',r,'en su sitio' if ok else 'MAL '+str(t),'| barra en',d.bar().getRect(),flush=True)
    bg(lambda:foto.shot(n.replace(' ','-'),w.output_name))
def va(h):
    w=h.windows[0];w.page('workspace');T(900);v=w.pages['workspace'];o=w.sc.geometry().topLeft();R=Raton()
    ps=[subprocess.Popen(['python3','-c',APP%('Uno',)*1 if 0 else APP.replace('%s','Uno')])];opened(h);tell(h,w,'1 normal')
    def grab(sides,dx,dy,n,dbl=False):
        e=v.edges[sides];c=e.mapToGlobal(e.rect().center() if len(sides)<2 else e.rect().bottomRight()-QPoint(3,3));c=(c.x(),c.y())
        if dbl:R.go(*c,T);R.click();T(90);R.click()
        else:R.drag(c,(c[0]+dx,c[1]+dy),T)
        R.go(o.x()+w.width()//2,o.y()+w.height()//2,T);T(900);tell(h,w,n)
    grab(('abajo',),0,25,'2 abajo a medias');grab(('abajo',),0,60,'3 abajo del todo');grab(('arriba',),0,-60,'4 arriba del todo')
    # la barra encogida: señalar un icono, abrir las dos esquinas
    R.go(o.x()+w.dock.left+60,o.y()+w.dock.bar().center().y(),T);T(700);k,x,_s=w.dock.spots()[0][2];R.go(o.x()+w.dock.left+x,o.y()+w.dock.bar().center().y(),T);T(900);tell(h,w,'5 icono señalado');print('señala',w.dock.index,w.dock.items[w.dock.index][1],h.vistas.said,flush=True)
    R.go(o.x()+w.width()//2,o.y()+w.height()//2,T);w.pill_fold.toggle(True);w.strip_fold.toggle(True);T(700);tell(h,w,'6 esquinas abiertas');w.pill_fold.toggle(False);w.strip_fold.toggle(False);T(400)
    ps.append(subprocess.Popen(['python3','-c',APP.replace('%s','Dos')]));opened(h,2);v.spread();T(1200);tell(h,w,'7 dos ventanas')
    for k in list(h.native.clients):h.native.minimize(k)
    T(1300);print('sin ventanas',w.slim,w.dock.high,w.pill.height(),flush=True);bg(lambda:foto.shot('8-sin-ventanas',w.output_name))
    h.bridge.Select(next(iter(h.native.clients)));T(1500);tell(h,w,'9 vuelve')
    grab(('abajo','derecha'),-300,-220,'10 mas pequeña')
    grab(('abajo','derecha'),0,0,'11 doble clic',True);grab(('abajo',),0,0,'12 doble clic otra vez',True)
    w.page('control');T(700);print('en Tu día',w.slim,w.dock.high,flush=True);w.page('workspace');T(900)
    (Path.home()/'.config/nimbo/hueco.json').write_text('{"*":[0.5,0.5]}');T(2300);tell(h,w,'13 desde Ajustes')
    w.page('legacy');T(600);p=w.pages['legacy'];h.state.setdefault('sample',{}).setdefault('agents',{})
    from legacy_investigacion import core
    old=core.records;core.records=lambda *a,**k:[{'kind':'x','status':'pausado','title':'Prueba','target':'t'}]
    p.sync_actividad();print('Actividad bien, filas',p.act_table.rowCount(),flush=True);core.records=old
    if len(h.windows)>1:print('la otra pantalla',h.windows[1].slim,h.windows[1].dock.high)
    for p in ps:p.kill()
    return 300
base.go([('',va)])
