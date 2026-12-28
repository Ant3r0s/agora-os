import os,sys,subprocess
H=os.path.expanduser;sys.path[:0]=['/tmp/caja',H('~/.local/share/nimbo-centro'),H('~/.local/share/taller')]
os.environ['GDK_BACKEND']='wayland'
import isla as I
from gi.repository import GLib,Gtk
n=[0];_p=I.Isla.paint
def pinta(s,*a):n[0]+=1;return _p(s,*a)
I.Isla.paint=pinta
def wait(ms):GLib.timeout_add(int(ms),Gtk.main_quit);Gtk.main()
fondo=None
if os.environ.get('P')=='fondo':
    fondo=Gtk.Window();fondo.set_default_size(800,500);fondo.show_all()
isla=I.Isla();wait(1500);print('arranque',n)
subprocess.Popen(['notify-send','-a','Chat','Ana','hola']);wait(1500);print('tras un aviso',n)
for k in range(5):isla.w.queue_draw();wait(200)
print('5 pedidas',n);isla.focus(0,0,True);wait(800);print('llena',isla.w.get_visible());isla.focus(0,0,False);wait(800);a=n[0]
for k in range(5):isla.w.queue_draw();wait(200)
print('de vuelta, 5 pedidas',n[0]-a,flush=True);os._exit(0)
