import os,sys,time
from pathlib import Path
H=Path.home();sys.path[:0]=[str(H/'.local/share/nimbo-centro'),str(H/'.local/share/taller')]
os.environ['GDK_BACKEND']='wayland'
c=H/'.config/Ágora';c.mkdir(parents=True,exist_ok=True);(c/'Apariencia.conf').write_text('[General]\nhora_vidrio=noche\n')
import cairo,dia,lienzo
from gi.repository import GLib,Gtk
S=[];real=lienzo.Sheet.__init__
def init(s,*a,**k):real(s,*a,**k);S.append(s)
lienzo.Sheet.__init__=init
n=time.time();R=lambda t,team,**k:dict(at=n-60,text=t,team=team,files=[],answer='',fail='',busy=False)|k
rows=[R('Revisa la factura de la luz y dime si ha subido',['research'],answer='ok'),R('Haz una web para el bar con la carta y las fotos',['forge'],files=['a','b'],answer='x'),R('Arregla el script de copias',['forge'],busy=True),R('Busca un hotel en Lisboa',['forge'],fail='x'),R('Hola qué tal',[],answer='x')]
def pic(name,at):
    s=S[0];s.born=time.monotonic()-at;b=cairo.ImageSurface(cairo.FORMAT_ARGB32,1366,768);t=time.process_time();s.draw(None,cairo.Context(b));print(name,'ms',round((time.process_time()-t)*1000),s.size(),flush=True);b.write_to_png('/tmp/fotos/'+name+'.png');return False
class E:x=300;y=300
def cpu():
    T0.append(time.process_time());return False
T0=[]
def end():
    print('cpu parado',round(time.process_time()-T0[0],2),'s en 2 s',flush=True);s=S[0];s.motion(None,E());E.x=304;s.motion(None,E());print('sigue');E.x=340;s.motion(None,E());return False
for at,f in ((2500,lambda:pic('1-inicio',5)),(2700,lambda:pic('2-vuelo',11.6)),(2900,lambda:pic('3-fabrica',15)),(3100,lambda:pic('4-plaza',25)),(3300,lambda:pic('5-final',46)),(3400,lambda:setattr(S[0],'born',time.monotonic()-5.2)),(3450,cpu),(5450,end)):GLib.timeout_add(at,f)
dia.show(rows);print('cerrado al mover',flush=True)
