import sys;sys.path.insert(0,'/tmp/caja')
import base,os,json,subprocess,shutil
from pathlib import Path
os.environ['QTWEBENGINE_DISABLE_SANDBOX']='1'
H=Path.home();S=H/'.local/state/nimbo/propios.json';S.parent.mkdir(parents=True,exist_ok=True);S.write_text('{"puestos":true,"antes":{}}')
for p in (H/'.config/nimbo/mesas.json',H/'.zsh_history'):p.unlink(missing_ok=True)
shutil.rmtree(H/'.local/state/nimbo/navegador',ignore_errors=True)
(H/'Documentos').mkdir(exist_ok=True);(H/'Documentos/caldera.txt').write_text('La caldera del bar pierde agua');(H/'.zsh_history').write_text(': 1766700000:0;grep -r caldera Documentos\n: 1766700100:0;export TOKEN=caldera_abcDEF123456789xyz\n')
real=subprocess.Popen
class P(real):
    def __init__(s,a,*k,**w):
        if isinstance(a,list) and a[:1]==['systemd-run']:a=a[5:]
        super().__init__(a,*k,**w)
subprocess.Popen=P
import centro,nimbo_mesas as M
from PyQt6.QtTest import QTest
import time
def until(fn,n=14):
    t=time.time()
    while time.time()-t<n:
        QTest.qWait(150)
        if fn():return True
    print('  no llega');return False
def show(h):print([(m['app'].split('.')[-1],m['title'][:26],m['screen'],m['space']) for m in h.native.clients.values()],flush=True)
def start(h):
    w=h.windows[0];n=h.native
    n.launch({'id':'org.nimbo.Archivos.desktop','name':'A','any_new':True,'argv':['/usr/bin/python',str(centro.HERE/'archivos.py'),'--montar',json.dumps([{'tabs':[str(H),str(H/'Documentos')],'at':1}])]},w);until(lambda:len(n.clients)==1)
    n.launch({'id':'org.nimbo.Terminal.desktop','name':'T','any_new':True,'argv':['/usr/bin/python',str(centro.HERE/'terminal.py'),'--montar',json.dumps([{'tabs':[{'d':'h','s':.4,'a':str(H/'Documentos'),'b':str(H)},str(H)],'at':0}])]},w);until(lambda:len(n.clients)==2)
    n.current[w.output_name]=2;w.pages['workspace'].change(2)
    n.launch({'id':'org.nimbo.Navegador.desktop','name':'N','any_new':True,'argv':['/usr/bin/python',str(centro.HERE/'navegador.py'),'http://localhost:9/uno']},w);until(lambda:len(n.clients)==3)
    w.open_compa('claude');QTest.qWait(1500);show(h);return 500
def keep(h):
    s=h.windows[0].open_compa('mesas');s.input.setText('Bar');s.keep();until(lambda:M.load());print(json.dumps(M.load(),ensure_ascii=False)[:1300]);return 500
def shut(h):
    for k in list(h.native.clients):h.native.close(k)
    until(lambda:not h.native.clients);h.windows[0].close_compa('claude');h.windows[0].close_compa('mesas');print('cerradas',len(h.native.clients));return 1500
def put(h):
    import mesas_vista
    t=time.time();mesas_vista.mount(h,M.load()[0]['id'],lambda x:print('dice',x));until(lambda:not h.mounting,30);print('tarda',round(time.time()-t,1));show(h);print('árbol',h.native.trees,'compas',[c.key for c in h.windows[0].compas]);print({k:[{x:y for x,y in s.items() if x!='titulo'} for s in v] for k,v in mesas_vista.ask_programs().items()});return 700
def again(h):
    import mesas_vista
    n=len(h.native.clients);mesas_vista.mount(h,M.load()[0]['id'],lambda x:0);until(lambda:not h.mounting,30);print('otra vez, sin duplicar',n==len(h.native.clients));return 500
def rec(h):
    s=h.windows[0].open_compa('recuerdos');s.input.setText('lo de la caldera');s.look();until(lambda:not s.busy,20);print('recuerdos',[(r['kind'],r['title'][:40]) for r in s.rows]);return 700
base.go([('0',lambda h:1800),('1',start),('2-guardar',keep),('3',shut),('4-montada',put),('',again),('5-recuerdos',rec)],500)
