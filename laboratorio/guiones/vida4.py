import sys,os,time,json,subprocess,zipfile
from pathlib import Path
H=Path.home();B=H/'.local/share/nimbo-centro';sys.path[:0]=[str(B),str(H/'.local/share/taller')]
import faulthandler;faulthandler.enable()
import casa,vitral,lazos,fotos_motor as M,random,colorsys
from PIL import Image,ImageDraw,ImageFilter
subprocess.run(['rm','-rf',str(M.FILE.parent),str(M.THUMBS),str(M.home()/'Prueba')])
for d in('Prueba/Playa','Prueba/Monte'):(M.home()/d).mkdir(parents=True,exist_ok=True)
random.seed(4);now=time.localtime()
for k in range(46):
    w,h=random.choice([(1200,800),(800,1200),(1000,1000),(1600,800)]);im=Image.new('RGB',(w,h));d=ImageDraw.Draw(im);b=random.random()
    for y in range(0,h,8):d.rectangle([0,y,w,y+8],fill=tuple(int(255*v) for v in colorsys.hsv_to_rgb((b+y/h*.25)%1,.55,.55+.4*y/h)))
    d.ellipse([w*.6,h*.15,w*.6+h*.2,h*.35],fill=(255,240,200));d.polygon([(0,h),(w*.4,h*.5),(w*.8,h)],fill=(30,60,70))
    e=im.getexif();y,m=(now.tm_year-1,now.tm_mon) if k<3 else (2024-k//20,1+k%12);e[0x010F]='Pixel';e.get_ifd(0x8769)[0x9003]=f'{y}:{m:02}:{now.tm_mday if k<3 else 1+k%27:02} 12:00:00'
    if k%2:e.get_ifd(0x8825).update({1:'N',2:(36.0+k%4,30.0,0.0),3:'W',4:(4.0,0.0,0.0)})
    im.save(M.home()/('Prueba/Playa' if k%3 else 'Prueba/Monte')/f'foto{k}.jpg',exif=e)
import fotos as A
from PyQt6.QtTest import QTest
from PyQt6.QtCore import Qt,QTimer,QPoint
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication
bad=[]
def oops(*a):
    import traceback;print('ERROR');traceback.print_exception(*a);bad.append(1);sys.stdout.flush()
sys.excepthook=oops
app=QApplication(['a']);app.setDesktopFileName(A.APP);app.setQuitOnLastWindowClosed(False);QIcon.setThemeName('ÁgoraGlass');vitral.choose(os.environ.get('HORA') or 'noche');vitral.install(app)
lazos._run=lambda a:print('LANZA',[str(x)[-90:] for x in a[1:]],flush=True)
def pic(w,n):QTest.qWait(400);w.grab().save(f'/tmp/fotos/{n}.png')
sh=app.shell=A.Programa(app);w=sh.open([])
t=time.time()
while (w.busy or not w.wall.rows) and time.time()-t<20:QTest.qWait(100)
QTest.qWait(2500);print('todas',len(w.wall.rows),len(w.wall.heads));pic(w,'mural')
w.go('albumes');QTest.qWait(400);print('álbumes',[r['titulo'] for r in w.wall.rows]);w.go('sitios');QTest.qWait(500);print('sitios',[(r['titulo'],r['detalle']) for r in w.wall.rows][:3]);M.name_place(w.wall.rows[0]['clave'],'Conil');w.look();pic(w,'sitios')
w.wall.opened.emit(0);print('dentro',len(w.wall.rows),w.head.text());w.go('recuerdos');print('recuerdos',len(w.wall.rows));w.go('fotos');w.search.setText('conil');w.look();print('conil',len(w.wall.rows));w.search.setText('playa enero');w.look();print('playa enero',len(w.wall.rows));w.search.clear();w.look()
c=w.wall.boxes[4].center().toPoint();QTest.mouseClick(w.wall.viewport(),Qt.MouseButton.LeftButton,pos=c);QTest.qWait(700);print('grande',w.pile.currentIndex(),w.big.k,not w.big.view.pix.isNull());pic(w,'grande')
print('gestos',sh.door.Gesto('siguiente'),w.big.k,sh.door.Gesto('corazon'),sh.door.Gesto('palma'),w.isFullScreen(),sh.door.Gesto('palma'),w.tour.isActive(),sh.door.Gesto('puno'));QTest.qWait(300);print('fuera',w.isFullScreen())
lazos.une(('foto',w.big.row()['ruta'],'x'),('persona','1','Ana'));w.big.go(w.big.k);w.menu([w.big.row()]);w.back();print('vuelve',w.pile.currentIndex(),w.wall.now)
QTest.mouseClick(w.wall.viewport(),Qt.MouseButton.LeftButton,Qt.KeyboardModifier.ControlModifier,w.wall.boxes[1].center().toPoint());QTest.mouseClick(w.wall.viewport(),Qt.MouseButton.LeftButton,Qt.KeyboardModifier.ControlModifier,w.wall.boxes[2].center().toPoint());print('elegidas',w.fact.text());w.like(w.wall.picked());w.back();w.go('gusta');print('gusta',len(w.wall.rows));w.go('fotos')
n=len(w.wall.rows);w.bin([w.wall.rows[0]]);QTest.qWait(1500);print('papelera',n-len(w.wall.rows),w.aviso.text.text())
z=Path('/tmp/takeout-1.zip');q=zipfile.ZipFile(z,'w');q.write(M.home()/'Prueba/Monte/foto6.jpg','Takeout/Google Fotos/Boda/b.jpg');q.close();w.takeout(str(z));QTest.qWait(1500);print('takeout',w.aviso.text.text(),(M.google_folder()).exists())
sh.order(json.dumps({'busca':'boda'}));print('boda',len(w.wall.rows));w.search.clear();w.look()
w.resize(400,560);pic(w,'f_e');vitral.choose('dia');vitral.paint(app);w.resize(1160,760);w.dressed();QTest.qWait(500);pic(w,'f_d')
subprocess.run(['rm','-rf',str(M.google_folder()),str(M.home()/'Prueba')]);w.close();QTest.qWait(200);print('errores',len(bad),flush=True);os._exit(0)
