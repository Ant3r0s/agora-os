import os,sys,time,types,subprocess
sys.path[:0]=['/tmp/caja',os.path.expanduser('~/.local/share/nimbo-centro'),os.path.expanduser('~/.local/share/taller')]
os.environ['GDK_BACKEND']='wayland'
import faulthandler;faulthandler.enable()
import isla as I
from gi.repository import Gdk,Gio,GLib,Gtk
from raton import Raton
bad=[];sys.excepthook=lambda *a:(__import__('traceback').print_exception(*a),bad.append(1))
bus=Gio.bus_get_sync(Gio.BusType.SESSION)
log=[]
X='<node><interface name="org.nimbo.Centro"><method name="Ir"><arg type="s" direction="in"/></method><method name="Launch"><arg type="s" direction="in"/></method><method name="Select"><arg type="s" direction="in"/></method><method name="Ventanas"><arg type="s" direction="out"/></method></interface></node>'
def called(_b,_s,_p,_i,m,a,r):
    log.append((m,a.unpack()));r.return_value(GLib.Variant('(s)',('[{"clave":"k1","titulo":"Presupuesto cocina.ods","app":"libreoffice"}]',)) if m=='Ventanas' else None)
bus.register_object('/Centro',Gio.DBusNodeInfo.new_for_xml(X).interfaces[0],called,None,None);Gio.bus_own_name_on_connection(bus,'org.nimbo.Centro',0,None,None)
from datetime import datetime,timedelta
import agenda_motor,notas_motor,contactos_motor
notas_motor.save({'id':'','titulo':'Receta de croquetas','texto':'Leche, harina y jamón'})
contactos_motor.save({'nombre':'Ana Prueba','correos':['ana@ejemplo.es'],'telefonos':[]})
back=Gtk.Window();back.set_default_size(900,500);back.show_all()          # una ventana normal debajo
AN=int(os.environ.get('ANCHO') or 1366)
isla=I.Isla();P=isla.panel
if os.environ.get('HORA')=='dia':
    import isla_panel;I.hour=isla_panel.hour=lambda:'dia';isla.wake()
def shot(n):
    import cairo
    s=cairo.ImageSurface(cairo.FORMAT_ARGB32,AN,660);c=cairo.Context(s);g=cairo.LinearGradient(0,0,AN,660);night=os.environ.get('HORA')=='noche'
    g.add_color_stop_rgb(0,*((.08,.2,.3) if night else (.6,.82,.9)));g.add_color_stop_rgb(1,*((.3,.12,.3) if night else (.95,.8,.65)));c.set_source(g);c.paint()
    for w in (isla.w,P.w):
        if w.get_visible():
            c.save();c.translate((AN-w.get_allocated_width())/2,0);q=cairo.ImageSurface(cairo.FORMAT_ARGB32,w.get_allocated_width(),660);w.draw(cairo.Context(q));c.set_source_surface(q);c.paint();c.restore()
    s.write_to_png(f'/tmp/fotos/{n}.png')
def wait(ms):
    GLib.timeout_add(int(ms),Gtk.main_quit);Gtk.main()
wait(2500);R=Raton()
shot('punto');print('punto visible',isla.w.get_visible(),'latido',isla.beat,isla.hits)
say=lambda *a,**k:subprocess.Popen(['notify-send',*a])
say('-a','Chat','Ana','¿Vienes esta tarde? He quedado con todos a las siete en la plaza y luego cenamos algo por ahí cerca, que hace tiempo que no nos vemos.');wait(300);say('-a','Correo','Factura de diciembre','Ya puedes verla');wait(900);shot('avisos')
isla.camera=['Zoom'];isla.wake();wait(400)
for r in list(isla.book.live):isla.leave(r['id'],2)
wait(800);R.go(AN/2,10,wait);wait(300);shot('encima');R.click();wait(1500)
print('abierto',P.is_open(),'teclado',P.focused,'activa',P.w.is_active(),'filas',[r['titulo'] for r in P.rows],'nuevos',len(P.fresh));shot('abierta')
_c=P.close
def cl():
    import traceback;print('CIERRA',P.w.is_active(),P.over,[f.name for f in traceback.extract_stack()[-6:-1]]);_c()
P.close=cl
av=[k for k,i in enumerate(P.items()) if i['t']=='aviso'][1];h=next(h for h in P.hits if h[4]==('i',av,''));R.go(AN/2-312+h[0]+100,h[1]+20,wait);R.click();wait(700);shot('desplegado');print('desplegado',P.wide_open)
def look(t,ms=1500):
    P.entry.set_text(t);wait(ms);print('·',t,'→',[(r['grupo'],r['titulo']) for r in P.rows][:7])
look('croquetas');shot('buscar');look('presupuesto');look('cita dentista mañana a las 5');look('escribe a ana');look('movil');shot('movil');look('12*3')
E=lambda n:types.SimpleNamespace(keyval=Gdk.keyval_from_name(n))
look('bluetooth');P.key(None,E('Down'));P.key(None,E('Up'));P.key(None,E('Return'));wait(900);print('orden',log[-1:],'cerrado',not P.is_open(),isla.w.get_visible())
P.open('volumen 200');wait(800);print([r['titulo'] for r in P.rows]);P.key(None,E('Escape'));print('vacía',P.entry.get_text()=='');wait(1200)
R.go(300,560,wait) if False else R.go(260,300,wait);R.click();wait(900);print('clic fuera: cerrado',not P.is_open(),P.w.get_visible())
P.motor.kill();wait(200);P.open('fortaleza');wait(1500);print('revive',[r['titulo'] for r in P.rows][:2])
P.close();wait(400);isla.camera=[];isla.wake();wait(700);isla.focus(*isla.where().unpack()[:2],True);wait(100);wait(500);print('a pantalla completa',isla.full,isla.w.get_visible());isla.focus(*isla.where().unpack()[:2],False);wait(400);print('vuelve',isla.full,P.w.get_visible(),bool(isla.hits),'latido',isla.beat)
isla.lock(True);print('bloqueado',isla.w.get_visible());P.open();print('no abre',not P.is_open());isla.lock(False);wait(1200);print('vuelve',isla.w.get_visible())
r=subprocess.Popen(['gdbus','call','--session','--dest','org.nimbo.Isla','--object-path','/Isla','--method','org.nimbo.Isla.Buscar','juegos'],stdout=subprocess.PIPE,text=True);wait(1500);print('por atajo',r.stdout.read().strip(),P.is_open(),[x['titulo'] for x in P.rows][:2])
P.stop_motor();print('errores',len(bad),flush=True);os._exit(0)
