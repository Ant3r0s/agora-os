import subprocess,sys,time,signal,os
from pathlib import Path
D=str(Path.home()/'.local/share/nimbo-centro')
V={
'ahora':"GLib.unix_signal_add(GLib.PRIORITY_HIGH, signal.SIGTERM, lambda *_: (print('  llega TERM, nivel',Gtk.main_level(),flush=True),Gtk.main_quit(),print('  tras quit',Gtk.main_level(),flush=True))[1])",
'normal':"GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, lambda *_: (print('  llega TERM',flush=True),Gtk.main_quit())[1])",
'tecla':"GLib.timeout_add(3000, lambda: (print('  quit por reloj',flush=True),Gtk.main_quit())[1])",
'os':"GLib.unix_signal_add(GLib.PRIORITY_HIGH, signal.SIGTERM, lambda *_: os._exit(0))"}
for n,l in V.items():
  for win in(0,1):
    code=f'''
import sys,os,signal,threading,time
sys.path[:0]=[{D!r}];os.environ['GDK_BACKEND']='wayland'
import lienzo
from gi.repository import GLib,Gtk,Gdk
if {win}:
    class C(lienzo.Sheet):
        def paint(self,c):c.set_source_rgb(.2,.4,.5);c.paint()
    x=C(None,Gdk.Display.get_default().get_monitor(0),True);x.w.show_all()
{l}
Gtk.main()
print('  sale de main',[t.name for t in threading.enumerate()],flush=True)
'''
    p=subprocess.Popen(['python3','-W','ignore','-c',code]);time.sleep(2.5);t=time.time()
    if n!='tecla':p.send_signal(signal.SIGTERM)
    try:p.wait(3);print(n,'ventana',win,'SALE',round(time.time()-t,2),p.returncode,flush=True)
    except subprocess.TimeoutExpired:print(n,'ventana',win,'NO SALE',flush=True);p.kill();p.wait()
