from base import *
import json,subprocess
sys.path.insert(0,'/tmp/caja')
from raton import Raton
import foto
C=Path.home()/'.config/nimbo';C.mkdir(parents=True,exist_ok=True);(C/'despejar.json').write_text(json.dumps({'activo':True,'segundos':5}))
R={}
def st(hub,t):
    for w in hub.windows:print(t,w.output_name,'limpia',w.cleared,'t',round(w.away,2),'ve',[x.isVisible() for x in (w.pill,w.system_strip,w.dock)],'pos',w.pill.pos().x(),w.pill.pos().y(),w.system_strip.pos().x(),w.system_strip.pos().y(),w.dock.y(),'pagina',w.stack.geometry().getRect(),'vidrios',sorted(k for k in w.glass.panes if k in('cab','est','barra','bulto')),flush=True)
    print('   raton en',hub.vigia.here,flush=True)
def snap(n):
    try:foto.shot(n,'Virtual-1')
    except Exception as e:print('foto',repr(e)[:200],flush=True)
def a(hub):
    r=subprocess.run([sys.executable,str(Path.home()/'.local/share/taller/register-kwin-script'),'nimbo-espacios',str(B/'espacios.js')],capture_output=True,text=True,timeout=8);print('guion',r.returncode,r.stderr[-200:])
    R['r']=Raton();g=[w for w in hub.windows][0].geometry();R['s']=[(s.name(),s.geometry()) for s in hub.app.screens()];go_to(0);return 700
def go_to(k,dx=0):
    c=R['s'][k][1].center();R['r'].go(c.x()+dx,c.y()-60,QTest.qWait)
def b(hub):st(hub,'inicio');snap('0-inicio');return 3500
def c(hub):st(hub,'antes');return 1500
def d(hub):
    for _ in range(12):
        if any(w.leaving for w in hub.windows):break
        QTest.qWait(60)
    QTest.qWait(300);st(hub,'a medias');snap('1-medias');return 1600
def e(hub):st(hub,'despejada');snap('2-limpia');return 1500
def f(hub):go_to(1);QTest.qWait(500);st(hub,'cruzo');snap('3-vuelve');return 1000
def g(hub):
    for w in hub.windows:
        if w.output_name==hub.vigia.here:hub.page_probe=w
    return 5500
def h(hub):st(hub,'la otra se despeja');w=next(w for w in hub.windows if w.output_name!=hub.vigia.here);w.page('apps');return 900
def i(hub):st(hub,'se abre Aplicaciones allí');return 200
def j(hub):
    hub.locked=True;return 1300
def k(hub):st(hub,'bloqueado');hub.locked=False;return 7500
def l(hub):st(hub,'tras desbloquear');(C/'despejar.json').write_text('{"activo": false}');return 1500
def m(hub):st(hub,'apagado en Ajustes');return 100
go([('',x) for x in (a,b,c,d,e,f,g,h,i,j,k,l,m)])
