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
def rise(h):
    a=h.windows[0].asoma;before=[r[0] for r in kw() if r[8]];a.line.enterEvent(None);until(lambda:a.shown and a.pane.isVisible(),what='asoma');a.going.stop();QTest.qWait(500);tell('asoma');print('foco igual',before==[r[0] for r in kw() if r[8]],before)
    a.pane.grab().save('/tmp/fotos/barra.png');print('repisas',json.loads((centro.R/'nimbo-ciudad.json').read_text())['repisas']);a.going.start();until(lambda:not a.shown,what='irse');return 200
def back(h):
    w=h.windows[0];h.native.maximize(K);until(lambda:not w.covered() and not w.asoma.line.isVisible(),what='restaurar');QTest.qWait(700)
    r=rows(h)[K];print('restaurada en su hueco',h.native.fits(r['rect'],h.native.tiles[w.output_name][K]),r['rect'],r['above']);return 200
def own(h):
    w=h.windows[0];run('const w=workspace.windowList().find(w=>String(w.internalId)==='+json.dumps(K)+');w.setMaximize(true,true);return 1');until(lambda:w.covered()==K,what='con su boton')
    w.open_compa('claude');until(lambda:not w.covered(),what='ceder');QTest.qWait(500);w.close_compa('claude');until(lambda:w.covered()==K,what='volver tras la lámina');QTest.qWait(400)
    w.pedir.toggle();until(lambda:not w.covered(),what='ceder a pedir');QTest.qWait(400);w.pedir.toggle();until(lambda:w.covered()==K,what='volver tras pedir')
    w.page('apps');until(lambda:not w.covered() and rows(h)[K]['minimized'],what='página');w.page('workspace');until(lambda:w.covered()==K and not rows(h)[K]['minimized'],what='volver a la página');QTest.qWait(600)
    print('sigue maximizada',rows(h)[K]['maximized'],rows(h)[K]['above'])
    o=next(k for k in w.pages['workspace'].ids() if k!=K);h.bridge.Select(o);until(lambda:not w.covered() and rows(h)[K]['maximized']==0,what='otra de al lado');print('pide otra: la maximizada cede');return 300
def end(h):
    w=h.windows[-1];k=w.pages['workspace'].current_id();h.native.maximize(k);until(lambda:w.covered()==k,what='segunda pantalla');QTest.qWait(500);r=rows(h)[k];print('segunda',r['rect'],r['output'],'trabajos',list(h.jobs))
    h.native.close(k);QTest.qWait(700);h.native.closed(k);until(lambda:not w.covered() and not w.asoma.line.isVisible(),what='cerrarla');print('cerrada, hilo fuera');h.arrange();QTest.qWait(2500);print('rehecho',len(h.windows));return 300
base.go([('',lambda h:1500),('',start),('',big),('',rise),('',back),('',own),('',end)],300)
