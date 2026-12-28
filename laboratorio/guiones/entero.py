import base,os,subprocess,sys,time,threading
from pathlib import Path
from PyQt6.QtTest import QTest
sys.path.insert(0,'/tmp/caja');import foto,raton
from PIL import Image
APP='''
import sys
from PyQt6.QtWidgets import *;from PyQt6.QtCore import *
a=QApplication(['x']);n=sys.argv[1];a.setDesktopFileName('org.prueba.'+n);w=QWidget();w.setWindowTitle(n);v=QVBoxLayout(w);v.setContentsMargins(0,0,0,0);b=QPushButton('pulsa');b.setMinimumSize(300,200);b.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding);v.addWidget(b);k=[0];C=['#902020','#209020']
def paint():b.setStyleSheet('border:0;background:'+C[k[0]%2])
def hit():k[0]+=1;open('/tmp/clic-'+n,'w').write(str(k[0]));paint()
m=QMenu(w);[m.addAction('op %d'%i) for i in range(5)]
b.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu);b.customContextMenuRequested.connect(lambda p:m.popup(b.mapToGlobal(p)))
b.clicked.connect(hit);paint();w.resize(420,300);w.show();a.exec()'''
procs=[];isla=[None];R=[None]
def bg(fn):                                       # KWin y Ágora se hablan: nada de esto puede parar el hilo de Ágora
    out=[];t=threading.Thread(target=lambda:out.append(fn()));t.start()
    while t.is_alive():QTest.qWait(20)
    return out[0] if out else None
def start(hub):
    isla[0]=subprocess.Popen(['python3',str(Path.home()/'.local/share/nimbo-centro/isla.py')],stdout=open('/tmp/fotos/isla.log','w'),stderr=subprocess.STDOUT)
    for n in ('Uno','Dos','Tres'):procs.append(subprocess.Popen(['python3','-c',APP,n]));QTest.qWait(1500)
    return 1500
def rects():
    from bridge import run
    return {r[0]:r[1:] for r in bg(lambda:run("return workspace.windowList().filter(w=>['Uno','Dos','Tres'].includes(String(w.caption))).map(w=>[String(w.caption),[w.frameGeometry.x,w.frameGeometry.y,w.frameGeometry.width,w.frameGeometry.height],w.minimized,w.output.name,w.noBorder]);"))}
def clics(hub):
    if not R[0]:R[0]=bg(raton.Raton)
    for n in ('Uno','Dos','Tres'):
        key=next((k for k,m in hub.native.clients.items() if m['title']==n),None);hub.bridge.Select(key);QTest.qWait(1300)
        (x,y,w,h),low,out,nob=rects()[n];cx,cy=int(x+w*.8),int(y+h*.75)
        ax,ay=bg(R[0].at);res=[]
        for i in range(2):
            ax,ay=bg(R[0].at)
            for k in range(10):R[0].say(f'm {(cx-ax)/10} {(cy-ay)/10}');QTest.qWait(12)
            QTest.qWait(80);R[0].click();QTest.qWait(500)
            f=Path('/tmp/clic-'+n);f=f.read_text() if f.exists() else '0'
            sx=next(s for s in hub.app.screens() if s.name()==out).geometry() if hasattr(hub,'app') else None
            bg(lambda:foto.shot(f'{n}{i}',out));im=Image.open(f'/tmp/fotos/{n}{i}.png').convert('RGB');g=[s for s in __import__('PyQt6.QtWidgets').QtWidgets.QApplication.screens() if s.name()==out][0].geometry()
            px=im.getpixel((cx-g.x(),cy-g.y()));res.append((f,'verde' if px[1]>px[0] and px[1]>px[2] else 'rojo' if max(px)>60 else px))
        print(n,out,'sin borde',nob,'sitio',(x,y,w,h),'clics->color',res,flush=True)
def menu(hub):
    before=set(hub.native.clients);R[0].click(True);QTest.qWait(3500)
    extra=[(m.get('app'),m.get('klass'),m.get('title')) for k,m in hub.native.clients.items() if k not in before];print('menú abierto, programas de más:',extra,flush=True)
    R[0].say('c 272')
def toggles(hub):
    s=hub.windows[0];said=[];old=s.toast;s.toast=lambda a,b:said.append(a)
    for n in ('cine','cine','ayudantes','ayudantes'):hub.bridge.util(n,s)
    s.toast=old;print('interruptores',said,'isla viva',isla[0].poll() is None,open('/tmp/fotos/isla.log').read()[-400:],flush=True)
base.go([('',start),('',clics),('',menu),('',toggles)])
