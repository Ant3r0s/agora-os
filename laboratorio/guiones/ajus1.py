import os,sys,time;sys.path[:0]=['/tmp/caja',os.path.expanduser('~/.local/share/nimbo-centro'),os.path.expanduser('~/.local/share/taller')]
import subprocess,foto
p=subprocess.Popen(['/usr/bin/python',os.path.expanduser('~/.local/share/nimbo-centro/ajustes.py'),'aspecto']);time.sleep(5)
from bridge import run
print(run("const w=workspace.windowList().find(w=>w.normalWindow);w.frameGeometry={x:10,y:4,width:1340,height:1060};return String(w.caption);"));time.sleep(2);foto.shot('aj');p.terminate()
