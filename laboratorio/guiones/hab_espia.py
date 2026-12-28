import os,sys,time
sys.path[:0]=[os.path.expanduser('~/.local/share/taller')]
import habitantes as H
from gi.repository import GLib,Gtk
import habitantes_vida as V
_p=V.Errand.play
def play(s,dt):
    _p(s,dt);w=s.cast[0];print(round(time.monotonic(),2),w.name,'turno',s.turn,w.state,round(w.x),round(w.y),w.support,'va',s.spot(),'pide',s.order['sitio'],'t',s.tries,'fin',s.over,'dice',w.message[:12],round(w.talk,1),flush=True)
V.Errand.play=play
_e=V.Scene.end
def end(s):
    if s.kind=='ayuda':
        import traceback;print('ACABA',''.join(traceback.format_stack(limit=4)),flush=True)
    _e(s)
V.Scene.end=end
town=H.Town();Gtk.main()
