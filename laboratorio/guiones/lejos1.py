import os,sys,time,json,subprocess
from pathlib import Path
H=Path.home();A=H/'.local/share/nimbo-centro';sys.path[:0]=['/tmp/caja',str(A),str(H/'.local/share/taller')]
(H/'.config/nimbo').mkdir(parents=True,exist_ok=True);(H/'.config/nimbo/sin-plasma').touch()
c=H/'.config/Ágora/Apariencia.conf';c.parent.mkdir(parents=True,exist_ok=True);c.write_text('[General]\nhora_vidrio=%s\n'%(os.environ.get('HORA') or 'noche'))
def shot(n):subprocess.run(['spectacle','-b','-n','-f','-o',f'/tmp/fotos/{n}.png'],capture_output=True,timeout=9);time.sleep(.5)
# ---- Archivos: abrir con, y otra máquina
(H/'nota.txt').write_text('hola\n');(H/'lejos/fotos').mkdir(parents=True,exist_ok=True);(H/'lejos/carta.txt').write_text('de la otra')
subprocess.Popen(['python3','-c','''
import gi
from gi.repository import Gio,GLib
X="""<node><interface name='org.kde.KIOFuse.VFS'><method name='mountUrl'><arg type='s' direction='in'/><arg type='s' direction='out'/></method></interface></node>"""
def call(c,s,p,i,m,a,r):
    u=a.unpack()[0]
    if 'casa' in u:GLib.timeout_add(900,lambda:r.return_value(GLib.Variant('(s)',('%s',))) and False)
    else:r.return_dbus_error('org.kde.KIOFuse.Error','Could not connect to host')
Gio.bus_own_name(Gio.BusType.SESSION,'org.kde.KIOFuse',0,lambda c,n:c.register_object('/org/kde/KIOFuse',Gio.DBusNodeInfo.new_for_xml(X).interfaces[0],call,None,None),None,None)
GLib.MainLoop().run()
'''%(H/'lejos')])
code='''
import sys;sys.argv=['archivos.py',%r];sys.path.insert(0,%r)
import subprocess,archivos,casa,conque
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication
from pathlib import Path
def shot(n):subprocess.run(['spectacle','-b','-n','-f','-o','/tmp/fotos/%%s.png'%%n],capture_output=True,timeout=9)
def win():return next(w for w in QApplication.topLevelWidgets() if hasattr(w,'connect_far'))
def one():
    w=win();print('tipo',w.apps_for(%r)[0],[a.get_id() for a in w.apps_for(%r)[1]][:5],flush=True)
    w.start_app=lambda a,p:print('abre',a.get_id(),p,flush=True);w.open_with(%r);QTimer.singleShot(1200,two)
def two():
    shot('abrircon');w=win();w.asking.accept();QTimer.singleShot(500,three)
def three():
    casa.ask=lambda *a,**k:('si',{'sitio':'sftp://yo@casa/cosas'});win().connect_far();QTimer.singleShot(400,lambda:shot('conectando'));QTimer.singleShot(3200,four)
def four():
    w=win();shot('lejos');print('estoy en',getattr(w,'path',None) or w.windowTitle(),flush=True)
    casa.ask=lambda *a,**k:('si',{'sitio':'smb://nadie/x'});w.connect_far();QTimer.singleShot(1800,five)
def five():
    shot('sin_conexion');w=win();print('aviso',w.aviso.text.text() if hasattr(w.aviso,'text') else '',flush=True)
    casa.ask=lambda *a,**k:('si',{'sitio':'http://x'});w.connect_far();QTimer.singleShot(400,lambda:(print('aviso',w.aviso.text.text(),flush=True),QApplication.quit()))
class App(archivos.QApplication):
    def __init__(s,*a):super().__init__(*a);QTimer.singleShot(3800,one)
archivos.QApplication=App
archivos.main()
'''%(str(H),str(A),*[str(H/'nota.txt')]*3)
q=subprocess.run(['timeout','28','python3','-c',code],cwd=str(A),capture_output=True,text=True);print(q.returncode,q.stdout[-1500:],q.stderr[-1500:])
