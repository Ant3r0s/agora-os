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
p.fillRect(60,70,700,420,QColor("#ffffff"));f.setPixelSize(34);f.setBold(True);p.setFont(f);p.drawText(90,125,"The lighthouse keeper");f.setBold(False);f.setPixelSize(17);p.setFont(f)
for n,r in enumerate(["Every evening the old man climbed the stairs to light the","lamp. Ships far away waited for that small yellow star, and","nobody in the village ever thanked him for it.","","One winter the storm broke the glass, and the whole coast","went dark for the first time in forty years."]):p.drawText(90,175+26*n,r)
p.fillRect(90,350,170,44,QColor("#1c5d99"));p.setPen(QColor("#ffffff"));p.drawText(112,378,"Read more");p.setPen(QColor("#333"));p.drawText(330,378,"Opening hours");p.drawText(560,378,"Contact us")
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
real=subprocess.Popen
FAKE=open('/tmp/caja/trad.txt').read() if os.path.exists('/tmp/caja/trad.txt') else ''
def P(a,*k,**w):
    if 'encima-es' in a:print('orden',a[2:]);a=['python3','-uc','import sys,time;sys.stderr.write("");d=sys.stdin.read();open("/tmp/fotos/entra.txt","w").write(d)\nfor l in open("/tmp/caja/trad.txt"):print(l.strip(),flush=True);time.sleep(.25)']
    return real(a,*k,**w)
lupa.subprocess.Popen=P
steps=[(1200,open_),(900,lambda:loop(40,60,740,440)),(3800,lambda:print(app.lupa.offers(),flush=True)),(50,lambda:foto('1-ofertas')),(100,lambda:app.lupa.do('sobre')),(700,lambda:foto('2-saliendo')),(3000,lambda:foto('3-puesta')),(100,lambda:print(app.lupa.offers(),app.lupa.about())),(100,lambda:app.lupa.do('trver')),(100,lambda:foto('4-original')),(100,lambda:app.lupa.away()),(300,lambda:os._exit(0))]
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
