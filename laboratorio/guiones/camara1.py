import os,sys
H=os.path.expanduser;sys.path[:0]=[H('~/.local/share/nimbo-centro'),H('~/.local/share/taller')]
os.environ['GDK_BACKEND']='wayland'
import ojo as O
from gi.repository import GLib,Gtk
def wait(ms):GLib.timeout_add(int(ms),Gtk.main_quit);Gtk.main()
o=O.Ojo();wait(4000);print('arranca',o.w.get_visible(),'talla',o.sharp,'problema',o.trouble);o.scale(270);wait(500);print('grande',o.sharp);o.shut();print('errores 0',flush=True);os._exit(0)
