import os,sys,time,subprocess,signal
from pathlib import Path
D=str(Path.home()/'.local/share/nimbo-centro')
P=os.environ['P'];Q=os.environ.get('Q') or 'motion'
open('/tmp/corre.py','w').write('''
import sys,time,faulthandler,signal,threading,os
sys.path[:0]=[%r,%r]
os.environ['GDK_BACKEND']='wayland'
faulthandler.register(signal.SIGUSR1,all_threads=True)
import dia
from gi.repository import GLib
last=[time.monotonic()];worst=[0]
def tic():
    n=time.monotonic();g=n-last[0];last[0]=n
    if g>.7:print('  hueco',round(g,2),flush=True)
    worst[0]=max(worst[0],g);return True
GLib.timeout_add(100,tic)
def rep():
    m=[l for l in open('/proc/self/status') if l[:5] in('VmRSS','VmSwa','Threa')];print('  vida',round(time.monotonic()-t0),'peor',round(worst[0],2),[x.split()[1] for x in m],'cpu',round(time.process_time(),1),flush=True);worst[0]=0;return True
t0=time.monotonic();GLib.timeout_add_seconds(8,rep)
dia.show()
print('SALE de show',[t.name for t in threading.enumerate()],flush=True)
'''%(D,str(Path.home()/'.local/share/taller')))
p=subprocess.Popen(['python3','/tmp/corre.py']);t=time.time()
def dpms(x):print('dpms',x,subprocess.run(['kscreen-doctor','--dpms',x],capture_output=True,text=True).stderr[-200:],flush=True)
time.sleep(14)
if P=='dpms':dpms('off');time.sleep(12);dpms('on');time.sleep(6)
elif P=='salida':
    print(subprocess.run(['kscreen-doctor','output.Virtual-1.disable'],capture_output=True,text=True));time.sleep(8);print(subprocess.run(['kscreen-doctor','output.Virtual-1.enable'],capture_output=True,text=True).returncode);time.sleep(6)
else:time.sleep(16)
print('vive',p.poll() is None,'-> TERM',flush=True);p.send_signal(signal.SIGTERM);t=time.time()
try:p.wait(6);print('sale en',round(time.time()-t,2),p.returncode,flush=True)
except subprocess.TimeoutExpired:
    print('NO SALE',flush=True);p.send_signal(signal.SIGUSR1);time.sleep(1);print(subprocess.run(['gdb','-p',str(p.pid),'-batch','-ex','thread apply all bt 25'],capture_output=True,text=True).stdout[-6000:])
    p.send_signal(signal.SIGTERM);time.sleep(2);print('segundo TERM',p.poll())
