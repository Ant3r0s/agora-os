import os,sys;B=os.path.expanduser('~/.local/share/nimbo-centro');sys.path[:0]=['/tmp/caja',B,os.path.expanduser('~/.local/share/taller')]
import faulthandler;faulthandler.enable()
from PyQt6.QtWidgets import QApplication
from PyQt6.QtTest import QTest
from PyQt6.QtCore import QTimer,Qt
import vitral,ajustes,ajustes_motor as m,equipo_motor as e,casa
app=QApplication(['a']);vitral.choose(os.environ.get('HORA') or 'noche');vitral.install(app)
def bad(*a):
    import traceback;print('ERROR');traceback.print_exception(*a);sys.stdout.flush()
sys.excepthook=bad
casa.run=lambda a:print('LANZA',[str(x)[-70:] for x in a],flush=True);casa.hub_call=lambda *a:print('PIDE',a,flush=True) or False
# un equipo de mentira, con de todo
m.wifi=lambda s=False:{'on':True,'redes':[{'nombre':'Casa','ahora':True,'guardada':True,'clave':True,'fuerza':82,'empresa':False},{'nombre':'Vecinos','ahora':False,'guardada':False,'clave':True,'fuerza':40,'empresa':False}]}
hecho=[]
e.tunnels=lambda:[{'id':'u1','nombre':'Trabajo','tipo':'WireGuard','on':True}]
e.pointers=lambda:[{'id':'/org/kde/KWin/InputDevice/event9','nombre':'Logitech M185','panel':False,'velocidad':50,'natural':False,'toque':False,'escribiendo':False,'zurdo':False,'rueda':1.0,'on':True},{'id':'/org/kde/KWin/InputDevice/event7','nombre':'ELAN','panel':True,'velocidad':60,'natural':True,'toque':True,'escribiendo':True,'zurdo':False,'rueda':1.0,'on':True}]
e.pointer_set=lambda *a:hecho.append(a)
e.places=lambda:[{'id':'HDMI-A-1','x':1366,'y':0,'w':1920,'h':1080,'principal':False},{'id':'eDP-1','x':0,'y':457,'w':1366,'h':768,'principal':True}]
m.screens=lambda:[{'id':'eDP-1','nombre':'La del portátil','modo':'1','modos':[('1','1366 × 768',60)],'escala':1,'giro':1,'principal':True},{'id':'HDMI-A-1','nombre':'La de fuera, HDMI','modo':'2','modos':[('2','1920 × 1080',75)],'escala':1,'giro':1,'principal':False}]
e.night=lambda:{'on':True,'calor':4500,'cuando':'horas','desde':'21:30','hasta':'07:00'}
import time as T;n=T.time();e.charge_story=lambda h=24:[(n-86400+k*3000,max(12,100-(k*7)%88)) for k in range(29)]
e.printers_near=lambda:[{'id':'ipp://x','nombre':'HP DeskJet 2700'}];m.printers=lambda:{'puesto':True,'escaner':True,'filas':[{'id':'HP','nombre':'HP','ahora':False,'estado':'Lista'}]}
s=ajustes.Programa(app);w=s.open(['red']);w.resize(1000,int(os.environ.get('ALTO_V') or 1040))
def go():
    for k in ajustes.BY:
        try:
            w.go(k);QTest.qWait(1100);w.grab().save(f'/tmp/fotos/{k}.png')
        except Exception:bad(*sys.exc_info())
    w.go('imprimir');QTest.qWait(500);w.find_printers();QTest.qWait(600);w.grab().save('/tmp/fotos/imprimir2.png')
    w.go('pantallas');QTest.qWait(900);p=w.findChild(ajustes.Plano);c=p.box(p.rows[1]).center().toPoint()
    QTest.mousePress(p,Qt.MouseButton.LeftButton,pos=c);QTest.mouseMove(p,c.__class__(c.x()+300,c.y()+20));QTest.qWait(100);QTest.mouseRelease(p,Qt.MouseButton.LeftButton,pos=c);QTest.qWait(300);print('plano',[(r['id'],r['x'],r['y']) for r in p.rows],flush=True);w.grab().save('/tmp/fotos/plano.png')
    w.find.setText('zurdo');QTest.qWait(500);w.grab().save('/tmp/fotos/busca.png');print('hecho',hecho,flush=True);os._exit(0)
QTimer.singleShot(900,go);app.exec()
