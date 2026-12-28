import os,sys,time,subprocess
from pathlib import Path
H=Path.home();f=H/'.config/nimbo/sin-plasma';f.parent.mkdir(parents=True,exist_ok=True);f.touch() if os.environ.get('P')=='si' else f.unlink(missing_ok=True)
p=subprocess.Popen(['python3',str(H/'.local/share/nimbo-centro/isla.py')],stdout=open('/tmp/fotos/isla.log','w'),stderr=subprocess.STDOUT,env={**os.environ,'GDK_BACKEND':'wayland'});time.sleep(9)
def t():
    out={}
    for d in os.listdir(f'/proc/{p.pid}/task'):
        s=open(f'/proc/{p.pid}/task/{d}/stat').read();r=s.rsplit(')',1)[1].split();out[d+s[s.index('('):s.rindex(')')+1]]=int(r[11])+int(r[12])
    return out
a=t();time.sleep(6);b=t();print({k:round((b[k]-a.get(k,0))/6,1) for k in b if b[k]-a.get(k,0)>1})
