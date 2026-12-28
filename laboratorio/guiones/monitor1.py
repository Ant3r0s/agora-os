import sys,os,time,subprocess
from pathlib import Path
H=Path.home();B=H/'.local/share/nimbo-centro';sys.path[:0]=[str(B),str(H/'.local/share/taller')]
import faulthandler;faulthandler.enable();faulthandler.dump_traceback_later(48,exit=True)
from PyQt6.QtTest import QTest
from PyQt6.QtCore import Qt,QPoint
from PyQt6.QtGui import QIcon,QImage,QPainter,QColor
from PyQt6.QtWidgets import QApplication
bad=[]
def oops(*a):
    import traceback;traceback.print_exception(*a);bad.append(1)
sys.excepthook=oops
import casa,monitor as M,monitor_motor as K,capturas as C,vitral
app=QApplication(['v']);app.setQuitOnLastWindowClosed(False);QIcon.setThemeName('ÁgoraGlass')
vitral.choose(os.environ.get('HORA') or 'noche');vitral.install(app)
def wait(fn,n=8):
    t=time.time()
    while time.time()-t<n:
        QTest.qWait(50)
        try:
            if fn():return True
        except Exception:pass
    return False
os.makedirs('/tmp/fotos',exist_ok=True)
victim=subprocess.Popen(['python3','-c','x=bytearray(90000000)\nimport time\ntime.sleep(300)']);stub=subprocess.Popen(['python3','-c','import signal,time\nsignal.signal(15,signal.SIG_IGN)\nx=bytearray(60000000)\ntime.sleep(300)'],executable='/usr/bin/python3')
M.ask=lambda *a,**k:'si'
w=M.Programa(app).open([]);print('mira',wait(lambda:w.last));QTest.qWait(900)
real=[dict(clave=n.lower(),nombre=n,icono=i,base=b,memoria=m*10**6,cpu=c,pids=[[1,0]]*k,ventana=0) for n,i,b,m,c,k in (('Navegador','org.nimbo.Navegador',False,1254,13.7,6),('Claude','claude',False,691,4,22),('Ágora','org.nimbo.Centro',True,395,2.7,12),('Terminal','org.nimbo.Terminal',False,180,0,3),('Escritorio','plasma',True,155,3.9,40),('Editor','org.nimbo.Editor',False,140,1,1),('Correo','org.nimbo.Correo',False,120,0,2),('Spotify','spotify',False,310,6,5),('Obsidian','obsidian',False,260,1,4),('KDE Connect','kdeconnect',False,44,0,1),('Yakuake','yakuake',False,39,0,1))]
v=dict(w.last,grupos=sorted(real,key=lambda g:-g['memoria']));w.timer.stop();w.show_it(v);QTest.qWait(900);w.grab();w.town.pick='claude';w.choose(v['grupos'][1]);w.grab().save('/tmp/fotos/m1.png')
print('sitios',len(w.town.spots));r,g=w.town.spots[0];QTest.mouseClick(w.town,Qt.MouseButton.LeftButton,pos=r.center().toPoint());print('toca',w.now['nombre'],w.b_end.isVisible())
w.b_list.click();w.grab().save('/tmp/fotos/m2.png');w.table.selectRow(2);print('lista',w.now['nombre'],'se cierra',w.b_end.isVisible())
def grp(p):
    import psutil;return dict(clave='x',nombre='Prueba',icono='',base=False,memoria=9e7,cpu=0,pids=[[p.pid,psutil.Process(p.pid).create_time()]])
w.choose(grp(victim));w.end();print('cierra',wait(lambda:victim.poll() is not None),victim.returncode);QTest.qWait(3600)
v=K.look();g=next(g for g in v['grupos'] if g['clave']=='py:Python');print('real',g['nombre'],round(g['memoria']/1e6));w.show_it(v);w.choose(g);w.end();print('se resiste y ofrece forzar',wait(lambda:w.b_force.isVisible(),7));QTest.qWait(500);print('sigue ofrecido',w.b_force.isVisible());w.choose(g);w.end(True);print('forzado',wait(lambda:stub.poll() is not None),stub.returncode)
g=dict(grp(subprocess.Popen(['sleep','60'])));g['pids'][0][1]-=5;print('número reutilizado no se toca',K.end(g)==0)
try:K.end(dict(g,base=True));print('MAL')
except ValueError as e:print('base:',e)
# ---- capturas
import shutil;shutil.rmtree(C.home(),ignore_errors=True)
def fake(args,**k):
    i=QImage(900,520,QImage.Format.Format_RGB32);i.fill(QColor('#e8efec'));p=QPainter(i);f=p.font();f.setPixelSize(34);p.setFont(f);p.setPen(QColor('#123'));p.drawText(40,90,'Tarjeta 4111 2222 y saldo de la cuenta');p.end();i.save(args[-1]);print('spectacle',args[2:5]);return None
class S:
    DEVNULL=-3;run=staticmethod(fake)
C.subprocess=S;casa.run=lambda a:print('LANZA',str(a[1])[-9:],a[2]);casa.hub_call=lambda *a:print('CIUDAD',a[0]) or True
s=C.Programa(app);c=s.open(['zona']);print('oculta',not c.isVisible(),'hecha',wait(lambda:c.isVisible() and not c.foto.image.isNull()),len(list(C.home().glob('*.png'))),'copiada',not QApplication.clipboard().image().isNull())
QTest.qWait(300);c.grab()
def drag(a,b):
    QTest.mousePress(c.foto,Qt.MouseButton.LeftButton,pos=QPoint(*a));QTest.mouseMove(c.foto,QPoint(*b));QTest.qWait(30);QTest.mouseRelease(c.foto,Qt.MouseButton.LeftButton,pos=QPoint(*b))
W,Hh=c.foto.width(),c.foto.height();drag((W//2,Hh*3//4),(W//2-80,Hh//3));c.pick('tapar');drag((W//3,Hh//8),(W//2,Hh//4));print('marcas',len(c.foto.past));c.save();QTest.qWait(300);c.grab().save('/tmp/fotos/c1.png');print(sorted(p.name[-14:] for p in C.home().glob('*.png')))
c.read();print('texto',wait(lambda:'saldo' in QApplication.clipboard().text().lower(),12),QApplication.clipboard().text()[:60]);c.pin();c.to_city();c.copy()
class N(S):run=staticmethod(lambda *a,**k:None)
C.subprocess=N;c.shoot('zona');print('cancelar vuelve',wait(lambda:c.isVisible() and not c.shooting))
print('errores',len(bad));sys.stdout.flush();os._exit(0)
