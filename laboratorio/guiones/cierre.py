import subprocess,time,os
from pathlib import Path
D=Path.home()/'.local/share/nimbo-centro';time.sleep(2)
for f,a in(('isla.py',[]),('gota.py',[])):
    p=subprocess.Popen(['python3','-W','ignore',str(D/f),*a],env={**os.environ,'GDK_BACKEND':'wayland'},stderr=subprocess.DEVNULL);time.sleep(5);v=p.poll();p.terminate();t=time.time()
    try:p.wait(6);print(f,'vivía',v is None,'cierra en',round(time.time()-t,2),flush=True)
    except subprocess.TimeoutExpired:print(f,'NO CIERRA',flush=True);p.kill()
