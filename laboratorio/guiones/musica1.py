import os,sys,time,subprocess,wave,struct,math
H=os.path.expanduser;sys.path[:0]=['/tmp/caja',H('~/.local/share/nimbo-centro'),H('~/.local/share/taller')]
os.environ['GDK_BACKEND']='wayland'
import isla as I
from gi.repository import Gio,GLib,Gtk
import cairo
bad=[];sys.excepthook=lambda *a:(__import__('traceback').print_exception(*a),bad.append(1))
pintadas=[0];_p=I.Isla.paint
def pinta(s,*a):pintadas[0]+=1;return _p(s,*a)
I.Isla.paint=pinta
isla=I.Isla();U=isla.music;AN=1366
I.hour=lambda:os.environ.get('HORA') or 'dia'
def wait(ms):GLib.timeout_add(int(ms),Gtk.main_quit);Gtk.main()
def shot(n):
    s=cairo.ImageSurface(cairo.FORMAT_ARGB32,440,220);c=cairo.Context(s);night=os.environ.get('HORA')=='noche';c.set_source_rgb(*((.12,.22,.32) if night else (.7,.85,.88)));c.paint();c.translate(20,0);q=cairo.ImageSurface(cairo.FORMAT_ARGB32,400,220);isla.w.draw(cairo.Context(q));c.set_source_surface(q);c.paint();s.write_to_png(f'/tmp/fotos/{n}.png')
def until(f,s=8):
    t=time.time()
    while not f() and time.time()-t<s:wait(100)
    return bool(f())
def press(key):
    shot('_')
    h=next((h for h in isla.hits if h[4:]==('m',key)),None)
    if not h:return print('NO ESTÁ',key,[x[4:] for x in isla.hits])
    import types;isla.click(None,types.SimpleNamespace(x=h[0]+h[2]/2,y=h[1]+h[3]/2,button=1));isla.hover(None,None);wait(700)
os.makedirs('/tmp/m',exist_ok=True)
for k in range(3):
    with wave.open(f'/tmp/m/Canción {k+1}.wav','w') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(b''.join(struct.pack('<h',int(500*math.sin(i*(.2+k*.1)))) for i in range(8000*60)))
wait(1500);shot('0sin');p=subprocess.Popen([sys.executable,'/tmp/caja/musica_real.py','/tmp/m'])
print('aparece',until(lambda:U.on(),9),U.now().get('title'),U.now().get('status'));wait(700);shot('1titulo');wait(5000);shot('2pequena')
isla.camera,isla.mic=['Cámara'],['Voz'];isla.spoke=-99;shot('2luces');isla.said_=0
print('toco',end=' ');press('abre');shot('3ficha');print(U.open,U.at());U.born=time.monotonic()-.07;shot('3crece');isla.camera,isla.mic=[],[]
a=U.at();wait(1500);print('avanza',U.at()-a>1)
press('salta');wait(1200);print('salta a la mitad',25<U.at()<36,U.at())
t=U.title;press('Next');until(lambda:U.title!=t,3);print('siguiente',t,'->',U.title)
press('PlayPause');print('pausa',until(lambda:U.now()['status']=='Paused',3));shot('4pausa');press('PlayPause');print('sigue',until(lambda:U.now()['status']=='Playing',3))
wait(5900);shot('5recogida');print('se recoge sola',not U.open)
isla.focus(*isla.where().unpack()[:2],False);wait(300);press('abre');print('estado',U.open,U.beat,isla.beat,isla.w.get_visible(),isla.full,U.on(),U.over(),isla.hits)
for _k in range(4):
    wait(700);print('  +',U.open,U.beat,len(isla.hits),pintadas,isla.w.get_mapped(),isla.w.get_window().is_visible())
wait(700);press('programa');wait(1800)
subprocess.run(['busctl','--user','call','org.nimbo.Musica','/Musica','org.nimbo.Musica','Estado'])
print('Música delante, pantalla completa',isla.full);r=subprocess.run([sys.executable,H('~/.local/share/nimbo-centro/melodia.py')],timeout=10);print('icono otra vez',r.returncode);wait(1200)
isla.focus(*isla.where().unpack()[:2],False);wait(300);press('abre');press('para');wait(500);print('parada: fuera de la isla',not U.on(),'proceso',p.poll())
isla.full=True;print('errores',len(bad),flush=True);p.kill();os._exit(0)
