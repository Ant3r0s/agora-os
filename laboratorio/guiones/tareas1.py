"""Progreso: un programa de KDE inventado, uno de Ubuntu, uno de Ágora y una cuenta atrás; con la mano encima, parar y pausar; y kioclient de verdad."""
import os,sys,time,json,subprocess
from pathlib import Path
H=Path.home();A=H/'.local/share/nimbo-centro';sys.path[:0]=['/tmp/caja',str(A),str(H/'.local/share/taller')]
(H/'.config/nimbo').mkdir(parents=True,exist_ok=True);(H/'.config/nimbo/sin-plasma').touch();(H/'.config/nimbo/reloj.json').unlink(missing_ok=True)
c=H/'.config/Ágora/Apariencia.conf';c.parent.mkdir(parents=True,exist_ok=True);c.write_text('[General]\nhora_vidrio=%s\n'%(os.environ.get('HORA') or 'noche'))
def shot(n):subprocess.run(['spectacle','-b','-n','-f','-o',f'/tmp/fotos/{n}.png'],capture_output=True,timeout=9);time.sleep(.3)
p=subprocess.Popen(['python3',str(A/'isla.py')],stdout=open('/tmp/fotos/isla.log','w'),stderr=subprocess.STDOUT,env={**os.environ,'GDK_BACKEND':'wayland'});time.sleep(4)
from gi.repository import Gio,GLib
b=Gio.bus_get_sync(Gio.BusType.SESSION);ctx=GLib.MainContext.default();got=[]
def pump(s):
    end=time.time()+s
    while time.time()<end:
        while ctx.pending():ctx.iteration(False)
        time.sleep(.02)
b.signal_subscribe(None,'org.kde.JobViewV3',None,None,None,0,lambda *a:got.append((a[4],a[2].rpartition('/')[2])))
b.signal_subscribe(None,'org.nimbo.Isla','Tareas',None,None,0,lambda *a:got.append(('tareas',a[5].unpack()[0])))
def call(path,i,m,a,name='org.kde.JobViewServer'):return b.call_sync(name,path,i,m,a,None,0,3000,None)
V=GLib.Variant
def job(app,cap=3,**k):
    path=call('/JobViewServer','org.kde.JobViewServerV2','requestView',V('(sia{sv})',(app,cap,{}))).unpack()[0];return path
def up(path,**k):call(path,'org.kde.JobViewV3','update',V('(a{sv})',({n:V('t' if n.endswith('Bytes') or n=='speed' else 'u' if n=='percent' else 'b' if n=='suspended' else 's',v) for n,v in k.items()},)))
rapid=job('org.kde.dolphin');pump(.3);call(rapid,'org.kde.JobViewV3','terminate',V('(usa{sv})',(0,'',{})))
one=job('org.kde.dolphin');up(one,title='Copiando',descriptionValue1='/home/ana/Vídeos/verano 2026.mkv',totalBytes=4_200_000_000,processedBytes=1_800_000_000,speed=62_000_000,percent=42,destUrl='file:///home/ana/x')
pump(1.8);shot('una')
b.emit_signal(None,'/x','com.canonical.Unity.LauncherEntry','Update',V('(sa{sv})',('application://org.telegram.desktop.desktop',{'count':V('x',7),'count-visible':V('b',True)})))
b.emit_signal(None,'/x','com.canonical.Unity.LauncherEntry','Update',V('(sa{sv})',('application://google-chrome.desktop',{'progress':V('d',.7),'progress-visible':V('b',True)})))
b.call_sync('org.nimbo.Isla','/Isla','org.nimbo.Isla','Actividad',V('(s)',(json.dumps({'id':'1','app':'org.nimbo.Archivos','titulo':'Comprimiendo','detalle':'proyecto.zip','parte':None,'para':True}),)),None,0,3000,None)
(H/'.config/nimbo/reloj.new').write_text(json.dumps({'alarmas':[],'cuentas':[{'id':'z','nombre':'Pasta','dura':600,'fin':time.time()+252,'queda':0}]}));os.rename(H/'.config/nimbo/reloj.new',H/'.config/nimbo/reloj.json')
pump(2);shot('varias')
from raton import Raton
r=Raton();w=lambda ms:pump(ms/1000);r.go(683,20,w);pump(.8);shot('lista')
import re
r.go(683+190-31,14+7+31,w);pump(.4);shot('encima');r.click();pump(.6)
r.go(683+190-31-32,14+7+31,w);pump(.2);r.click();pump(.6);up(one,suspended=True);pump(.6);shot('pausa')
print('señales',got)
f=lambda:sum(map(int,open(f'/proc/{p.pid}/stat').read().split()[13:15]))
r.go(300,500,w);pump(1);x=f();pump(3);print('CPU con cuatro en marcha',round((f()-x)/3,1),'%')
call(one,'org.kde.JobViewV3','terminate',V('(usa{sv})',(5,'No queda sitio en el disco',{})));pump(1);shot('fallo')
b.close_sync(None);time.sleep(1.5);shot('sin_programa')
os.makedirs('/dev/shm/kio',exist_ok=True);subprocess.run('head -c 900M /dev/zero > /dev/shm/kio/grande.bin',shell=True)
k=subprocess.Popen(['kioclient','--interactive','copy','/dev/shm/kio/grande.bin',str(H/'grande.bin')],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
for _ in range(14):
    time.sleep(.3);print('kio',subprocess.run(['busctl','--user','call','org.nimbo.Isla','/Isla','org.nimbo.Isla','EnMarcha'],capture_output=True,text=True).stdout.strip(),k.poll())
    if k.poll() is not None:break
k.poll() is None and k.kill();(H/'grande.bin').unlink(missing_ok=True);subprocess.run(['rm','-r','/dev/shm/kio'])
print('isla viva',p.poll());print('\n'.join(l for l in open('/tmp/fotos/isla.log').read().split('\n') if 'Deprec' not in l)[-1800:])
