import sys;sys.path.insert(0,'/tmp/caja')
import base,os,json,subprocess,time
from pathlib import Path
H=Path.home();S=H/'.local/state/nimbo/propios.json';S.parent.mkdir(parents=True,exist_ok=True);S.write_text('{"puestos":true,"antes":{}}')
real=subprocess.Popen
class P(real):
    def __init__(s,a,*k,**w):
        if isinstance(a,list) and a[:1]==['systemd-run']:a=a[5:]
        super().__init__(a,*k,**w)
subprocess.Popen=P
import centro,foto
from bridge import run
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QPushButton
from PyQt6.QtCore import QEvent
def until(fn,n=8,what=''):
    t=time.time()
    while time.time()-t<n:
        QTest.qWait(80)
        if fn():print('  bien',what,round(time.time()-t,1),flush=True);return True
    print('  NO LLEGA',what,flush=True);return False
def raw():return {r['id']:r for r in __import__('espacios').native_info()}
def como(h,t):w=h.windows[0];print('  >>',t,'visible',w.isVisible(),'delante',h.foreground,'ciudad',w.city_mode,'pagina',w.here(),'vidrio',type(w.glass).__name__,w.glass.frames,'low',[bool(m.get('low')) for m in h.native.clients.values()],w.pages['workspace'].shown(),flush=True)
def fotoq(h,n):como(h,n);QTest.qWait(1000);done=[];h.submit('foto',lambda:foto.shot(n+'-Virtual-0'),lambda _:done.append(1));until(lambda:done,9,'foto '+n);h.windows[0].grab().save('/tmp/fotos/g'+n+'-Virtual-0.png')
def app(h,w,d):
    n=h.native;c=len(n.clients)
    n.launch({'id':'org.nimbo.Archivos.desktop','name':'A','any_new':True,'argv':['/usr/bin/python',str(centro.HERE/'archivos.py'),'--montar',json.dumps([{'tabs':[str(d)],'at':0}])]},w);until(lambda:len(n.clients)==c+1,14,'abrir')
def inner():return []
def all_(h):
    w=h.windows[0];v=w.pages['workspace'];n=h.native
    como(h,'inicio');fotoq(h,'inicio');print('vista cargada',subprocess.run(['qdbus6','org.kde.KWin','/Scripting','isScriptLoaded','nimbo-vistas'],capture_output=True,text=True).stdout.strip(),'pregunta',h.vistas.asking is not None)
    app(h,w,H);app(h,w,'/usr/share');a,b=list(n.clients);v.spread();QTest.qWait(1200)
    print('clientes',len(n.clients));como(h,'repartidas');fotoq(h,'dos');n.minimize(b);until(lambda:raw()[b]['minimized'] and v.shown()==[a],what='minimiza b, queda a');QTest.qWait(700)
    key=next(k for k,x in w.dock_windows.items() if a in x);print('barra',key,[i[6] for i in w.dock.items if i and i[0]==key])
    k=next(i for i,x in enumerate(w.dock.items) if x and x[0]==key);x=next(x for i,x,_ in w.dock.spots()[0] if i==k)
    w.dock.point(k,w.dock.left+x);until(lambda:h.vistas.said['clase']=='vista',3,'pide vista');QTest.qWait(700);print(inner(),h.vistas.said);fotoq(h,'vista');w.dock.point(-1,None);h.vistas.mouse(True);QTest.qWait(700);print('sigue con el ratón dentro',h.vistas.said['clase']);h.vistas.mouse(False);QTest.qWait(600);print('se va',h.vistas.said['clase'],[r for r in inner() if 'vista' in r[0]])
    head=v.heads[a];bt=next(x for x in head.findChildren(QPushButton) if x.text()=='–');QApplication=base.QApplication;QApplication.sendEvent(bt,QEvent(QEvent.Type.Enter));until(lambda:h.vistas.said['clase']=='rotulo',3,'nombre');QTest.qWait(500);print([r for r in inner() if 'rotulo' in r[0]]);fotoq(h,'nombre');QApplication.sendEvent(bt,QEvent(QEvent.Type.Leave))
    bt.click();until(lambda:raw()[a]['minimized'] and not v.shown(),what='las dos abajo');QTest.qWait(2500);print('siguen abajo',[r['minimized'] for r in raw().values()],'estado',[i[6] for i in w.dock.items if i and i[0]==key]);fotoq(h,'nada')
    h.bridge.Traer(b);until(lambda:not raw()[b]['minimized'] and v.shown()==[b],what='vuelve b sola')
    h.bridge.Select(a);until(lambda:set(v.shown())=={a,b},what='vuelven a su reparto')
    QTest.qWait(1500);run('const w=workspace.windowList().find(w=>String(w.internalId)==='+json.dumps(a)+');w.minimized=true;return 1');until(lambda:n.clients[a].get('low') and v.shown()==[b],what='minimizada por KWin: se respeta')
    QTest.qWait(1500);run('const w=workspace.windowList().find(w=>String(w.internalId)==='+json.dumps(a)+');w.minimized=false;workspace.activeWindow=w;return 1');until(lambda:not n.clients[a].get('low') and a in v.shown(),what='levantada por KWin')
    QTest.qWait(1200);n.detach(a);QTest.qWait(1500);run('const w=workspace.windowList().find(w=>String(w.internalId)==='+json.dumps(a)+');w.minimized=true;return 1');until(lambda:any(i and i[0]=='suelta:'+a for i in w.dock.items),what='la suelta minimizada tiene icono')
    n.bring(a);until(lambda:not raw()[a]['minimized'] and not n.lost,what='y vuelve')
    h.bridge.Cerrar(b);until(lambda:b not in raw(),what='cerrar desde la vista');print('clientes al final',len(n.clients),'(deben ser 1 o 0)');return 200
base.go([('',all_)],300)
