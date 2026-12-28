from base import *
import agenda_motor as A,lazos
from datetime import datetime,timedelta
ran=[];lazos._run=lambda a:ran.append(a[-3:])
n=datetime.now().replace(minute=0,second=0,microsecond=0)+timedelta(hours=1)
A.save({'titulo':'Dentista','inicio':n.isoformat()[:16],'fin':(n+timedelta(hours=1)).isoformat()[:16],'todo':0})
def a(h):
    h.windows[0].page('control');QTest.qWait(1800);v=h.windows[0].pages['control'];print('banda',v.band.events,'filas',v.shown);v.band.opened.emit();print(ran);return 300
def b(h):
    from PyQt6.QtDBus import QDBusConnection
    h.windows[0].Palette() if hasattr(h.windows[0],'Palette') else h.bridge.Palette();QTest.qWait(800);print('sin isla, página',h.windows[0].here());return 200
go([('1',a),('2',b)])
