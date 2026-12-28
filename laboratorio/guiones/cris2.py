import os,sys,time,random
from pathlib import Path
H=Path.home();sys.path[:0]=[str(H/'.local/share/nimbo-centro'),str(H/'.local/share/taller'),'/tmp/caja']
os.environ['GDK_BACKEND']='wayland'
import cairo,lienzo,cristales as K
from gi.repository import Gtk,GLib,Gdk
random.seed(3)
def pic(o,n,w,h):
    b=cairo.ImageSurface(cairo.FORMAT_ARGB32,int(w),int(h));c=cairo.Context(b);o.draw(None,c)
    f=cairo.ImageSurface(cairo.FORMAT_ARGB32,int(w),int(h));c=cairo.Context(f);c.set_source_rgb(.2,.35,.42);c.paint();c.set_source_surface(b);c.paint();f.write_to_png('/tmp/fotos/'+n+'.png')
v=K.Vidriero();T=[];caught=[]
real=K.Caida.__init__
def init(s,*a):real(s,*a);caught.append(s)
K.Caida.__init__=init
rows,_=K.shards(800,500)
def area(p):return abs(sum(p[i][0]*p[(i+1)%len(p)][1]-p[(i+1)%len(p)][0]*p[i][1] for i in range(len(p))))/2
print('cubre',round(sum(area(p) for p,_c in rows)/(800*500),3),len(rows),flush=True)
def go():v.smash(100,60,900,560,'#4f9cf5','Facturas de diciembre - Archivos',lambda:T.append('recoger'));return False
def shoot(n):
    s=caught[0];t=time.process_time();pic(s,n,s.box[2],s.box[3]);print(n,'ms',round((time.process_time()-t)*1000),flush=True);return False
def rest():
    print('cayendo',v.falling,'pedazos',len(v.left),flush=True);p=v.left[0];pic(p,'9-pedazo',K.WIDE,K.TALL);p.leave(True);print(T,len(v.left),flush=True)
    for k in range(5):v.smash(100,60,20,20,'#4f9cf5',str(k),lambda:0)
    print('tope',len(v.left),flush=True);v.smash(1e5,0,300,300,'#4f9cf5','fuera',lambda:0);v.clear();print('limpio',len(v.left),flush=True)
    os._exit(0)
for at,f in ((1200,go),(1290,lambda:shoot('1')),(1550,lambda:shoot('2')),(1900,lambda:shoot('3')),(2800,rest)):GLib.timeout_add(at,f)
Gtk.main()
