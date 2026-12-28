import sys,os,time,json,subprocess,types
from pathlib import Path
H=Path.home();B=H/'.local/share/nimbo-centro';sys.path[:0]=[str(B),str(H/'.local/share/taller')]
import ojo as O,threading
def wait(fn,n=12):
    t=time.time()
    while time.time()-t<n:
        if fn():return True
        time.sleep(.15)
    return False
calls=[];real=subprocess.run
def run(a,**k):
    if a[0]=='playerctl':
        calls.append(a[1:])
        return types.SimpleNamespace(stdout=PLAY,returncode=0)
    if a[0]=='wpctl':calls.append(a);return types.SimpleNamespace(stdout='Volume: 0.50',returncode=0)
    return real(a,**k)
O.subprocess.run=run;PLAY='chrome.instance1\tPaused\nagora_musica\tPlaying\n'
o=O.Ojo.__new__(O.Ojo);o.cam=(0,0,150,84);o.shards=[];o.count=0;o.lesson=None;o.town=lambda **k:None
def act(n):
    o.act(n);t=time.time()
    while threading.active_count()>1 and time.time()-t<6:time.sleep(.05)
    return o.burst['words']
print('sin ventana',act('palma'),calls);calls.clear()
PLAY='chrome.instance1\tPaused\nagora_musica\tPaused\n';print('sigue el mismo',act('palma'),calls[-1]);PLAY='';print('nada',act('siguiente'));calls.clear()
p=subprocess.Popen(['/usr/bin/python',str(B/'agenda.py')])
print('la Agenda habla',wait(lambda:O.HANDS.exists()));time.sleep(1.2);print(O.HANDS.read_text())
print('siguiente',act('siguiente'),'| anterior',act('anterior'),'| arriba',act('arriba'),calls)
row=json.loads(O.HANDS.read_text());print('no suyo',O.Ojo.mine('puno'),'raro',end=' ')
O.HANDS.write_text(json.dumps({**row,'app':'org.kde.x;rm'}));print(O.Ojo.mine('siguiente'))
O.HANDS.write_text(json.dumps(row));p.terminate();p.wait();PLAY='agora_musica\tPlaying\n';calls.clear();print('cerrada, vuelve a la música',act('siguiente'),calls)
os._exit(0)
