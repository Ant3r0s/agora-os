import sys,os,time,json,subprocess
from pathlib import Path
H=Path.home();B=H/'.local/share/nimbo-centro';sys.path[:0]=['/tmp/caja',str(B),str(H/'.local/share/taller')];os.environ['NIMBO_AO']='null'
import vitral,casa
from PyQt6.QtTest import QTest
from PyQt6.QtGui import QIcon
from PyQt6.QtCore import QTimer,Qt,QPoint
from PyQt6.QtWidgets import QApplication,QPushButton
bad=[]
def oops(*a):
    import traceback;traceback.print_exception(*a);bad.append(1)
sys.excepthook=oops
app=QApplication(['h']);app.setQuitOnLastWindowClosed(False);QIcon.setThemeName('ÁgoraGlass');vitral.choose(os.environ.get('HORA') or 'noche');vitral.install(app)
F='/tmp/fotos/'
import ajustes,ajustes_motor as M,limpio,codigo_qr
print('clave leída bien',M.wifi_key('Casa Vidrio')=='a\\b:c;d,"ñ1')
limpio.ready=lambda:True
M.sound=lambda:{'salidas':[{'id':'a','nombre':'Altavoces','volumen':60,'mudo':False,'ahora':True}],'entradas':[{'id':'m','nombre':'Micrófono del portátil','volumen':80,'mudo':False,'ahora':True}],'programas':[],'limpio':{'puede':True,'on':True,'micro':'m'}}
import equipo_motor as E
E.pointers=lambda:[{'id':'1','nombre':'ELAN','panel':True,'velocidad':0,'natural':True,'toque':True,'escribiendo':True,'zurdo':False,'rueda':1.0,'desliza':1.0}] 
sh=ajustes.Programa(app);w=sh.open()
for part in('sonido','aparatos','red'):
    w.go(part);QTest.qWait(1500);w.grab().save(F+part+'.png')
def snap():
    d=app.activeModalWidget();d.grab().save(F+'qr.png');c=d.findChild(codigo_qr.Codigo);c.grab().save(F+'solo.png');d.accept()
QTimer.singleShot(1800,snap);b=[x for x in w.findChildren(QPushButton) if x.text()=='Compartir'];print('compartir en',len(b),'redes');b[0].click();QTest.qWait(2600)
w.close()
import melodia,ecualizador as Q
subprocess.run('ffmpeg -loglevel error -y -f lavfi -i "sine=f=1000:d=60" /tmp/a.wav',shell=True)
sh=melodia.Programa(app);w=sh.open([]);w=w or sh.windows[0];QTest.qWait(700)
sh.sound.play('/tmp/a.wav');QTest.qWait(1200)
said=[];real=sh.sound.write;sh.sound.write=lambda *a:(said.append(a),real(*a))
w.tones();d=w.board;QTest.qWait(400)
c=d.board;cw,ch=c.cell();QTest.mouseClick(c,Qt.MouseButton.LeftButton,pos=QPoint(int(cw*5.5),int(20+ch*1.5)));QTest.qWait(300);QTest.keyClick(c,Qt.Key.Key_Right);QTest.keyClick(c,Qt.Key.Key_Down)
QTest.qWait(1200);print('tras tocar',sh.eq);print('órdenes',[a for a in said if a[0]!='observe_property'][:4],len(said))
sh.set_eq(dict(Q.WAYS)['Fiesta']);sh.song={'titulo':'x','autor':'','fuente':'archivo','url':'/tmp/a.wav','dura':60}
import musica
class L:levels=[.9,.8,.7,.6,.5,.8,.4,.3,.6,.7,.5,.4,.3,.5,.6,.4];beat=0;want=lambda s:s
musica.LISTENER=L();QTest.qWait(700);d.grab().save(F+'eq.png')
sh.sound.play('/tmp/a.wav');QTest.qWait(800);print('sigue sonando',sh.sound.at>0,'sin errores del reproductor')
sh.keep();print('guardado',json.loads(melodia.STATE.read_text())['tono']);d.answer('cero');print('plano',sh.eq,repr(Q.chain(sh.eq)));d.answer('no');QTest.qWait(200);print('cerrado',casa.alive(w.board));sh.sound.stop()
print('malo',Q.tidy('abc'),Q.tidy([99]*10));print('errores',len(bad),flush=True);os._exit(0)
