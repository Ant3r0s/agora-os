import subprocess,sys,time;from pathlib import Path
sys.path[:0]=[str(Path.home()/'.local/share/taller')]
import workspace as w
from bridge import run
f=Path('/tmp/g.js')
T="workspace.windowList;callDBus('org.freedesktop.DBus','/','org.freedesktop.DBus','NameHasOwner','GUION-%s');"
m=subprocess.Popen(['dbus-monitor','--session',"member='NameHasOwner'"],stdout=open('/tmp/m.txt','w'));time.sleep(1)
for v in ('uno','uno','dos','dos','tres'):
    f.write_text(T%v);w.register('prueba',f);print(v,w._scripting('isScriptLoaded','prueba').stdout.strip(),flush=True);time.sleep(.4)
m.terminate();print([l.strip() for l in open('/tmp/m.txt') if 'GUION' in l])
