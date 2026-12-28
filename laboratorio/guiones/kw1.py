# P: qml = cargar la pieza y enseñar; foto = solo spectacle sin pieza; minima = QML mínimo
import subprocess,os,time,json,sys
from pathlib import Path
sys.path[:0]=[str(Path.home()/'.local/share/taller'),str(Path.home()/'.local/share/nimbo-centro')]
import workspace
P=os.environ.get('P')
def alive():return subprocess.run(['qdbus6','org.kde.KWin','/KWin','org.kde.KWin.currentDesktop'],capture_output=True).returncode==0
from PyQt6.QtWidgets import QApplication,QLabel
from PyQt6.QtCore import QObject,pyqtSlot,pyqtClassInfo,QTimer
from PyQt6.QtDBus import QDBusConnection,QDBusMessage
from PyQt6.QtTest import QTest
app=QApplication([]);w=QLabel('HOLA VENTANA');w.resize(500,300);w.setStyleSheet('background:#fa5');w.setWindowTitle('Prueba');w.show();QTest.qWait(700)
from vistas import Vistas
v=Vistas()
if os.environ.get('Q')=='tip':
    import vistas as VV,tempfile;q=Path(VV.__file__).with_name('vistas.qml').read_text().replace('Qt.BypassWindowManagerHint | ','Qt.ToolTip | ');Path('/tmp/tip.qml').write_text(q)
    v.install=lambda:workspace.register('nimbo-vistas',Path('/tmp/tip.qml'),declarative=True)
if os.environ.get('Q')=='tipo':
    import vistas as VV;q=Path(VV.__file__).with_name('vistas.qml').read_text().replace('        title: \'nimbo','        property int kwin_windowType: 16\n        title: \'nimbo');Path('/tmp/tip.qml').write_text(q)
    v.install=lambda:workspace.register('nimbo-vistas',Path('/tmp/tip.qml'),declarative=True)
@pyqtClassInfo('D-Bus Interface','org.nimbo.Centro')
class B(QObject):
    @pyqtSlot(int,QDBusMessage)
    def Vista(s,n,m):print('  pregunta',n,flush=True);v.asked(n,m)
    @pyqtSlot(str)
    def Traer(s,k):print('  traer',k,flush=True)
b=B();bus=QDBusConnection.sessionBus();print(bus.registerObject('/Centro',b,QDBusConnection.RegisterOption.ExportAllSlots),bus.registerService('org.nimbo.Centro'))
if P in('qml','qmlfoto'):
    v.install();QTest.qWait(1500);print('viva',alive(),'pregunta',v.asking is not None,flush=True)
    from bridge import run
    rows=run("return workspace.windowList().map(w=>[String(w.internalId),String(w.caption),w.layer]);");print(rows)
    ident=next(r[0] for r in rows if r[1].startswith('Prueba'))
    v.say({'clase':'vista','x':600,'y':700,'caja':[0,0,1366,768],'color':'#4f9cf5','lado':230,'filas':[{'id':ident,'titulo':'Prueba','baja':False}]});QTest.qWait(1500)
    [print('  ',r) for r in run("return workspace.windowList().map(w=>[String(w.caption),'capa',w.layer,'normal',w.normalWindow,'tip',w.tooltip,'osd',w.onScreenDisplay,'tipo',w.windowType,'clase',String(w.resourceClass),'desk',String(w.desktopFileName),'skip',w.skipTaskbar,w.skipPager,w.skipSwitcher,w.managed,w.popupWindow,w.frameGeometry.x,w.frameGeometry.y,w.frameGeometry.width,w.frameGeometry.height]);")];print(alive(),flush=True)
for q,wh in(('vista',None),):
    if P=='qml':
        import struct
if P in('foto','qmlfoto'):
    r=subprocess.run(['spectacle','-b','-n',os.environ.get('Q') or '-f','-o','/tmp/fotos/f-Virtual-0.png'],timeout=20,capture_output=True,text=True);print('foto',r.returncode,r.stderr[-300:],'viva',alive(),flush=True)
v.hide();QTest.qWait(700);print('final viva',alive(),flush=True);os._exit(0)
