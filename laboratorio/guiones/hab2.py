import os,sys,time,json
os.environ['GDK_BACKEND']='wayland';sys.path[:0]=[os.path.expanduser('~/.local/share/taller'),os.path.expanduser('~/.local/share/nimbo-centro')]
import faulthandler;faulthandler.enable()
import habitantes as H,tono,cairo,traceback
from gi.repository import Gtk,GLib
sys.excepthook=lambda *a:(print('ERROR'),traceback.print_exception(*a),sys.stdout.flush())
said=[];_s=H.Dweller.say
def say(w,t,s=6,think=False):said.append((round(time.monotonic()-T0,1),w.name,t));return _s(w,t,s,think)
H.Dweller.say=say;T0=time.monotonic()
town=H.Town()
def run(s):GLib.timeout_add(int(s*1000),Gtk.main_quit);Gtk.main()
def shot(n):
    ss=list(town.skins.values());p=cairo.ImageSurface(cairo.FORMAT_ARGB32,120*len(ss),110);c=cairo.Context(p);c.set_source_rgb(.75,.85,.88);c.paint()
    for k,s in enumerate(ss):c.save();c.translate(120*k,0);H.draw(c,s.who,time.monotonic(),town.life.mood);c.restore()
    p.write_to_png(f'/tmp/fotos/{n}.png')
def put(t,a,on=True):tono.write({'titulo':t,'autor':a,'suena':on,'colores':[]} if t else {})
def state(n):print(n,[(s.who.state,s.who.scene and s.who.scene.kind) for s in town.skins.values()],'|',[x for x in said][-9:],flush=True);said.clear()
run(5);state('sin música')
put('Sonne','Rammstein');run(7);shot('rock');state('rock');put('Nuvole Bianche','Ludovico Einaudi');run(7);shot('suave');state('suave')
put('Nuvole Bianche','Ludovico Einaudi',False);run(5);state('pausa');put('','');run(4);state('parada');put('Ojos así','Shakira');run(12);state('latino');os._exit(0)
