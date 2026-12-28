import os,sys,time,types,json
os.environ['GDK_BACKEND']='wayland';sys.path[:0]=[os.path.expanduser('~/.local/share/taller')]
import faulthandler;faulthandler.enable()
import habitantes as H,nimbo_liga as L,cairo
from gi.repository import Gtk,GLib,Gdk
bad=[]
def oops(*a):
    import traceback;traceback.print_exception(*a);bad.append(1)
sys.excepthook=oops
if L.PATH.exists():L.PATH.unlink()
town=H.Town()
def run(s):
    GLib.timeout_add(int(s*1000),Gtk.main_quit);Gtk.main()
def shot(n):
    t=town.things[town.life.home];p=cairo.ImageSurface(cairo.FORMAT_ARGB32,210,210);c=cairo.Context(p);c.set_source_rgb(.1,.2,.25);c.paint();q=cairo.ImageSurface(cairo.FORMAT_ARGB32,210,210);t.paint(None,cairo.Context(q));c.set_source_surface(q);c.paint();p.write_to_png(f'/tmp/fotos/{n}.png')
print('pantallas',len(town.monitors()));town.external_monitor=lambda:town.monitors()[-1]
with L.book() as b:b['casa_epoch']=time.time()-400
run(4);print('vecinos',len(town.skins),'casa',town.life.home and (town.life.home.level,round(town.life.home.x),round(town.life.home.y)))
if not town.life.home:town.settle_home();town.look();run(1)
h=town.life.home;t=town.things[h];print('zona',t.shape);shot('solido')
E=lambda **k:types.SimpleNamespace(**k)
opened=[];town.popup=lambda rows,e:opened.append([r[0] if r else '—' for r in rows])
t.press(None,E(button=1,x=100,y=150));t.release(None,E(button=1,x=100,y=150));t.press(None,E(button=3,x=1,y=1));print('menús',len(opened),opened[0])
x=h.x;t.press(None,E(button=1,x=100,y=150));t.motion(None,E(x=160,y=90));t.release(None,E(button=1,x=100,y=150));print('arrastra',round(h.x-x),L.house_pos());run(1.2);print('sigue ahí',round(h.x-x))
rows={r[0]:r[1] for r in town.house_rows() if r};rows['Translúcido'][2][1]();run(.3);shot('vidrio');print('vidrio',L.state()['casa_vidrio']);rows['El ratón lo atraviesa']();run(.3);print('pasa',t.shape)
{r[0]:r[1] for r in town.house_rows() if r}['Que se pueda tocar']();rows['Que crezca hasta'][1][1]();run(1);print('tope',h.level);rows['Que crezca hasta'][3][1]();run(.5);print('otra vez',h.level)
L.tune_house(vidrio=1);H._house[1]=None;rows['Destruirlo']()
for k in(1,2,3):run(.35);shot(f'cae{k}')
run(1.6);print('destruida',town.life.home.level,t.shards,round(time.time()-L.house_epoch()));shot('nueva')
rows['Quitarlo']();run(.8);print('quitada',town.life.home,h in town.things);town.menu(next(iter(town.skins.values())),None);print(opened[-1]);town.put_house(True);run(.6);print('puesta',bool(town.life.home));town.popup=H.Town.popup.__get__(town);
print('errores',len(bad),flush=True);os._exit(0)
