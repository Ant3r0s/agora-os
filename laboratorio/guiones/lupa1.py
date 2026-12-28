import sys;sys.path.insert(0,'/tmp/caja')
import os,gi,shutil,subprocess
from pathlib import Path
H=Path.home();sys.path[:0]=[str(H/'.local/share/nimbo-centro'),str(H/'.local/share/taller')]
import sys as S;S.argv=['lienzo.py']
import lienzo as L,lupa,lupa_motor as M
from gi.repository import Gdk,GLib,GdkPixbuf,Gio
os.environ['QT_QPA_PLATFORM']='offscreen'
subprocess.run(['python3','-c','''
from PyQt6.QtGui import *
a=QGuiApplication([]);i=QImage(1366,768,QImage.Format.Format_RGB32);i.fill(QColor("#e9eef0"));p=QPainter(i);f=QFont("Noto Sans");f.setPixelSize(17);p.setFont(f)
for n,r in enumerate([("Producto","Unidades","Precio"),("Tomate rama","12","3,40"),("Aceite","4","28,90"),("Harina","30","0,85")]):
  for k,c in enumerate(r):p.drawText(90+170*k,150+34*n,c)
f.setPixelSize(54);p.setFont(f);p.drawText(90,480,"Noche de Jazz");f.setPixelSize(22);p.setFont(f);p.drawText(90,520,"Sábado 9 de enero, 21:30");p.drawText(90,552,"Teatro Principal")
p.end();i.save("/tmp/pan.png")'''],check=True)
app=L.App()
app.set_flags(Gio.ApplicationFlags.HANDLES_COMMAND_LINE|Gio.ApplicationFlags.NON_UNIQUE)
import tempfile
class E:
    def __init__(s,x,y,b=1):s.x,s.y,s.button=x,y,b
def open_():
    app.hold();app.lupa=lupa.Lupa(app,Gdk.Display.get_default().get_monitor(0),GdkPixbuf.Pixbuf.new_from_file('/tmp/pan.png'),tempfile.TemporaryDirectory())
def loop(x,y,w,h):
    import math
    l=app.lupa;pts=[(x+w/2+w/2*1.0*math.cos(t/20*6.283),y+h/2+h/2*math.sin(t/20*6.283)) for t in range(21)]
    l.press(None,E(*pts[0]));[l.motion(None,E(*p)) for p in pts[1:]];l.release()
def pic(n):subprocess.run(['spectacle','-b','-n','-f','-o',str(Path(os.environ.get('SALIDA','/tmp/caja-out'))/(n+'.png'))])
steps=[(1200,open_),(900,lambda:loop(60,100,500,190)),(3500,lambda:print('1',app.lupa.found[0],app.lupa.about(),app.lupa.offers(),flush=True)),(100,lambda:foto('tabla')),(1500,lambda:loop(50,400,520,180)),(3500,lambda:print('2',app.lupa.about(),app.lupa.offers(),flush=True)),(100,lambda:foto('cita')),
(1500,lambda:app.lupa.do('cita0')),(500,lambda:print('citas',[p.read_text()[:300] for p in (H/'Documentos/Citas').glob('*')],'cerrada',app.lupa is None,flush=True)),(200,open_),(600,lambda:loop(700,100,300,200)),(2500,lambda:print('3',app.lupa.found,flush=True)),(100,lambda:app.lupa.do('clavar')),(900,lambda:print('clavado',sum(len(b.pins) for b in app.boards.values()),flush=True)),(100,lambda:foto('clavado')),(1200,lambda:os._exit(0))]
def foto(n):
    import cairo
    w=app.lupa or list(app.boards.values())[0];b=cairo.ImageSurface(cairo.FORMAT_ARGB32,1366,768);w.draw(None,cairo.Context(b));b.write_to_png('/tmp/fotos/'+n+'.png')
def go(k=0):
    if k<len(steps):
        def f():
            try:steps[k][1]()
            except Exception as e:
                import traceback;traceback.print_exc();print('ERROR',repr(e),flush=True)
            go(k+1);return False
        GLib.timeout_add(steps[k][0],f)
app.connect('startup',lambda *_:go());app.hold();app.run(['x'])
