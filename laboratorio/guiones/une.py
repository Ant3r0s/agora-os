import sys;sys.path.insert(0,'/tmp/caja')
import base,os,json,subprocess
from pathlib import Path
H=Path.home();S=H/'.local/state/nimbo/propios.json';S.parent.mkdir(parents=True,exist_ok=True);S.write_text('{"puestos":true,"antes":{}}')
got=[];real=subprocess.Popen
class P(real):
    def __init__(s,a,*k,**w):
        if isinstance(a,list) and a[:1]==['systemd-run']:got.append(a[5:]);a=a[5:]
        super().__init__(a,*k,**w)
subprocess.Popen=P
import centro
def wait(n):return lambda h:n
def b(h):return next(o for o in (h.bridge,) ) if hasattr(h,'bridge') else None
def pins(h):
    import vitral_escritorio as v;print('anclados',v.pins());h.windows[0].fill_dock()
def openf(h):h.windows[0].open_pin('org.nimbo.Archivos');return 5000
def term(h):h.windows[0].open_pin('org.nimbo.Terminal');return 5000
def cmd(h):h.windows[0].command_app(['konsole','-e','bash','-c','echo dentro > /tmp/fotos/dentro; sleep 20'],'org.kde.konsole');return 4000
def wins(h):print('lanzados',[[x.split('/')[-1] for x in a] for a in got]);print('ventanas KWin',[(m.get('app'),m.get('title')) for m in h.native.clients.values()]);print('orden',os.path.exists('/tmp/fotos/dentro'))
def call(m,*a):
    p=real(['gdbus','call','--session','--dest','org.nimbo.Centro','--object-path','/Centro','--method','org.nimbo.Centro.'+m,*a],stdout=-1,stderr=-2,text=True)
    from PyQt6.QtTest import QTest
    for _ in range(40):
        if p.poll() is not None:break
        QTest.qWait(100)
    print(m,p.poll(),p.stdout.read().strip()[:200])
def adj(h):
    (H/'nota.txt').write_text('x');call('Adjuntar',json.dumps([str(H/'nota.txt')]),'claude');return 1800
def con(h):call('Contar','ls: no existe','');return 1200
def ter(h):call('Terminal',str(H));return 4000
def inside(h):
    import terminales_estancia as t;t.manager(h).new(h.windows[0]);return 1500
base.go([('0',lambda h:2500),('1-barra',pins),('2',openf),('3',term),('4',cmd),('5',wins),('6-adjuntar',adj),('7-contar',con),('8',ter),('9',wins),('10-dentro',inside)],700)
