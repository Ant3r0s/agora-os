import os,sys,subprocess,time
sys.path[:0]=['/tmp/caja',os.path.expanduser('~/.local/share/nimbo-centro'),os.path.expanduser('~/.local/share/taller')]
from foto import shot
P=os.environ['P']
def alive(n):
    r=subprocess.run(['pgrep','-c','kwin_wayland'],capture_output=True,text=True).stdout.strip();print(n,'kwin',r,flush=True)
if 'i' in P:subprocess.Popen(['python3',os.path.expanduser('~/.local/share/nimbo-centro/isla.py')],env={**os.environ,'GDK_BACKEND':'wayland'})
if 'g' in P:subprocess.Popen(['python3','-c','import gi;gi.require_version("Gtk","3.0");from gi.repository import Gtk;w=Gtk.Window();w.set_default_size(900,500);w.show_all();Gtk.main()'],env={**os.environ,'GDK_BACKEND':'wayland'})
time.sleep(4);alive('antes')
if 'r' in P:
    from raton import Raton
    R=Raton();time.sleep(1);alive('ratón')
try:shot('a');alive('foto')
except Exception as e:print('FALLO',str(e)[:90],flush=True)
