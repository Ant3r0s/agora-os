import sys;sys.path.insert(0,'/tmp/caja')
import faulthandler;faulthandler.dump_traceback_later(57,exit=True)
import functools;print=functools.partial(print,flush=True)
import base,os,json,subprocess,time,shutil,foto
from pathlib import Path
H=Path.home();S=H/'.local/state/nimbo/propios.json';S.parent.mkdir(parents=True,exist_ok=True);S.write_text('{"puestos":true,"antes":{}}')
for f in ('.local/state/nimbo/ayudantes.json','.config/nimbo/ayudantes.json'):(H/f).unlink(missing_ok=True)
D=next((H/n for n in ('Downloads','Descargas') if (H/n).is_dir()),H/'Downloads');D.mkdir(exist_ok=True);(D/'presupuesto cocina.pdf').write_text('x'*999);os.utime(D/'presupuesto cocina.pdf',(time.time()-900,)*2)
real=subprocess.Popen
class P(real):
    def __init__(s,a,*k,**w):
        if isinstance(a,list) and a[:1]==['systemd-run']:a=a[5:]
        super().__init__(a,*k,**w)
subprocess.Popen=P
(H/'.config/nimbo').mkdir(parents=True,exist_ok=True);(H/'.config/nimbo/extras.json').write_text('{"habitantes":true}')
import centro,ayudantes,ayudantes_motor as A
from PyQt6.QtTest import QTest
A.GAP=A.SAME=0
hab=real(['/usr/bin/python',str(H/'.local/share/taller/habitantes.py')],env={**os.environ,'GDK_BACKEND':'wayland'},stdout=open('/tmp/fotos/hab.log','w'),stderr=subprocess.STDOUT)
def until(fn,n=10,what=''):
    t=time.time()
    while time.time()-t<n:
        QTest.qWait(100)
        if fn():return True
    print('  NO LLEGA',what);return False
def snap(n):
    import threading
    t=threading.Thread(target=foto.shot,args=(n,));t.start();until(lambda:not t.is_alive(),6,'foto')
def start(h):
    QTest.qWait(3500);h.share_city();n=h.native;w=h.windows[0]
    n.launch({'id':'org.nimbo.Archivos.desktop','name':'A','any_new':True,'argv':['/usr/bin/python',str(centro.HERE/'archivos.py'),str(H)]},w);until(lambda:n.clients,14,'abrir')
    print('ofrece',until(lambda:h.ayudantes.now,8,'oferta'));print([(r['tema'],r['texto']) for r,_k,_t in h.ayudantes.now.values()]);QTest.qWait(8000);snap('a-ventana');return 100
def yes(h):
    i=next(iter(h.ayudantes.now));seen=[];j=h.toast if hasattr(h,'toast') else None
    subprocess.run(['true']);h.ayudantes.answer(i,'si');QTest.qWait(1800);k=next(iter(h.native.clients));m=h.native.clients[k];print('ahora',m['title'],'dicho',A.SAID.exists() and list(json.loads(A.SAID.read_text())['caso'].items()));return 300
def shut(h):
    for k in list(h.native.clients):h.native.close(k)
    QTest.qWait(1500);h.native.clients.clear();(D/'fotos del viaje.zip').write_text('y'*99);os.utime(D/'fotos del viaje.zip',(time.time()-20,)*2);h.ayudantes.last=-99
    h.ayudantes.beat();print('cerrado',until(lambda:h.ayudantes.now,6,'oferta 2'),[(r['tema'],r['texto']) for r,_k,_t in h.ayudantes.now.values()]);QTest.qWait(5200);return 100
def opens(h):
    if h.ayudantes.now:h.ayudantes.answer(next(iter(h.ayudantes.now)),'si')
    print('se abre',until(lambda:h.native.clients,14,'abrir'));QTest.qWait(2500);print([m['title'] for m in h.native.clients.values()]);print(open('/tmp/fotos/hab.log').read()[-700:]);hab.kill();return 100
base.go([('0',lambda h:300),('1-oferta',start),('2-si',yes)],300)
