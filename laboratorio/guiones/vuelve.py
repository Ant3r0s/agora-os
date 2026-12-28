import sys,os,time,subprocess,signal,threading
from pathlib import Path
H=Path.home();D=H/'.local/share/nimbo-centro';sys.path[:0]=['/tmp/caja',str(D),str(H/'.local/share/taller')]
from raton import Raton
V=os.environ['P']
w=Path('/tmp/vigila.py');w.write_text(f'''
import sys;sys.path.insert(0,{str(D)!r});import os,dia
real=os.execvp
def go(a,b):b[b.index('timeout')+1]='4';print('ARRANCA',b[:4],flush=True);real(a,b)
os.execvp=go;dia.watch()
''')
for _ in range(40):
    if subprocess.run(['busctl','--user','status','org.kde.KWin'],capture_output=True).returncode==0:break
    time.sleep(.2)
time.sleep(1);s=subprocess.Popen(['python3',str(w)]);r=Raton()
def saver():
    out=[]
    for x in subprocess.run(['pgrep','-f','dia.py solo'],capture_output=True,text=True).stdout.split():
        try:c=open(f'/proc/{x}/cmdline','rb').read()
        except OSError:continue
        if c and b'swayidle' not in c and b'sh\0-c' not in c:out.append(int(x))
    return out
def layers():
    from bridge import run
    return run("return workspace.windowList().filter(w=>String(w.caption).includes('Lienzo')||String(w.resourceClass).includes('dia')).length")
def until(f,n):
    t=time.time()
    while time.time()-t<n:
        if f():return round(time.time()-t,2)
        time.sleep(.05)
bad=0
for k in range(3):
    a=until(saver,14);time.sleep(2.5);p=saver()
    if V=='dpms':subprocess.run(['kscreen-doctor','--dpms','off'],capture_output=True);time.sleep(3)
    if V=='atascado' and p:os.kill(p[0],signal.SIGSTOP)
    r.say('m 40 30');time.sleep(.1);r.say('m 20 10');t=until(lambda:not saver(),6)
    if V=='dpms':subprocess.run(['kscreen-doctor','--dpms','on'],capture_output=True)
    print(V,k,'sale a los',a,'pid',p,'se quita en',t,'capas',layers(),flush=True);bad+=t is None or not p
print('FALLOS',bad,flush=True);s.kill();os._exit(0)
