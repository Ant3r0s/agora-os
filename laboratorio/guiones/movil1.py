import sys;sys.path.insert(0,'/tmp/caja')
import base,subprocess
from pathlib import Path
real=subprocess.Popen
class P(real):
    def __init__(s,a,*k,**w):
        if isinstance(a,list) and a[:1]==['systemd-run']:a=a[5:]
        super().__init__(a,*k,**w)
subprocess.Popen=P
import telefono_vista as T
S=lambda h:next(c for c in h.windows[0].compas if c.key=='telefono')
def tries(h):
    s=S(h);s.toast=lambda t:print('dice',t);s.spot,s.code='192.168.1.40:37215','111111';s.do(T.pair,s.spot,s.code);base.QTest.qWait(900);s.do(T.pair,s.spot,'123456');base.QTest.qWait(900);s.do(T.pair,'; rm','123456');base.QTest.qWait(700);s.do(T.connect,'192.168.1.40:40001');return 1500
def bring(h):
    s=S(h);s.bring('192.168.1.40:40001','Pixel 9');base.QTest.qWait(3500);print([(m['app'],m['title']) for m in h.native.clients.values()],Path('/tmp/adb.log').read_text().split('código')[1:]);return 300
base.go([('0',lambda h:(h.windows[0].open_compa('telefono'),2500)[1]),('1-listo',tries),('2-ventana',bring)],500)
