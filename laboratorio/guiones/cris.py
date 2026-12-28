import sys;sys.path.insert(0,'/tmp/caja')
import base,os,json,subprocess,time
from pathlib import Path
H=Path.home();S=H/'.local/state/nimbo/propios.json';S.parent.mkdir(parents=True,exist_ok=True);S.write_text('{"puestos":true,"antes":{}}')
real=subprocess.Popen;LOG=[]
class P(real):
    def __init__(s,a,*k,**w):
        if isinstance(a,list) and a[:1]==['systemd-run']:a=a[5:]
        if isinstance(a,list) and 'Romper' in a:LOG.append(a[8:])
        super().__init__(a,*k,**w)
subprocess.Popen=P
import centro
real(['/usr/bin/python',str(centro.HERE/'isla.py')],stdout=open('/tmp/fotos/isla.log','w'),stderr=subprocess.STDOUT,env={**os.environ,'GDK_BACKEND':'wayland'})
def until(fn,n=12):
    t=time.time()
    while time.time()-t<n:
        base.QTest.qWait(120)
        if fn():return True
    print('  no llega');return False
from PyQt6.QtDBus import QDBusConnection
def start(h):
    b=QDBusConnection.sessionBus();print('centro en el bus',b.interface().isServiceRegistered('org.nimbo.Centro').value(),b.interface().isServiceRegistered('org.nimbo.Isla').value())
    h.native.launch({'id':'org.nimbo.Archivos.desktop','name':'A','any_new':True,'argv':['/usr/bin/python',str(centro.HERE/'archivos.py'),'--montar',json.dumps([{'tabs':[str(H),'/usr/share'],'at':1}])]},h.windows[0]);until(lambda:len(h.native.clients)==1);base.QTest.qWait(4300);return 100
def shut(h):
    k=next(iter(h.native.clients));h.native.close(k);base.QTest.qWait(1500);h.native.closed(k);until(lambda:not h.native.clients);until(lambda:LOG,3);print('romper',LOG);print('guardado',h.recogida.rows);return 1800
def back(h):
    r=subprocess.run(['busctl','--user','call','org.nimbo.Centro','/Centro','org.nimbo.Centro','Recoger','s',h.recogida.rows[0]['id']],capture_output=True,text=True) if 0 else h.recogida.back()
    until(lambda:h.native.clients);import mesas_vista;base.QTest.qWait(700);print('vuelve',[(m['title'],m['space']) for m in h.native.clients.values()],mesas_vista.ask_programs());h.windows[0].open_compa('mesas');return 700
base.go([('0',start),('1-rota',shut),('2-vuelve',back)],400)
