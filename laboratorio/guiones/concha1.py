"""La isla en el papel del escritorio de KDE: volumen, brillo, portapapeles, bandeja."""
import os,sys,time,subprocess
from pathlib import Path
H=Path.home();sys.path[:0]=['/tmp/caja',str(H/'.local/share/nimbo-centro'),str(H/'.local/share/taller')]
(H/'.config/nimbo').mkdir(parents=True,exist_ok=True);(H/'.config/nimbo/sin-plasma').touch()
c=H/'.config/Ágora/Apariencia.conf';c.parent.mkdir(parents=True,exist_ok=True);c.write_text('[General]\nhora_vidrio=%s\n'%(os.environ.get('HORA') or 'noche'))
kded=subprocess.Popen(['kded6'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
p=subprocess.Popen(['python3',str(H/'.local/share/nimbo-centro/isla.py')],stdout=open('/tmp/fotos/isla.log','w'),stderr=subprocess.STDOUT,env={**os.environ,'GDK_BACKEND':'wayland'});time.sleep(5)
def run(*a,**k):return subprocess.run(a,capture_output=True,text=True,timeout=8,**k)
def osd(m,*a):r=run('busctl','--user','call','org.kde.plasmashell','/org/kde/osdService','org.kde.osdService',m,*a);print(m,a,r.returncode,r.stderr.strip()[-160:],flush=True)
import foto
out=os.environ.get('SAL','')
def shot(n):
    time.sleep(.75);r=run('spectacle','-b','-n','-f','-o',f'/tmp/fotos/{n}.png');print('foto',n,r.returncode,flush=True);time.sleep(2.2)
osd('volumeChanged','ii','60','100');shot('vol60')
osd('volumeChanged','ii','130','150');shot('vol130')
osd('volumeChanged','ii','0','100');shot('mudo')
osd('screenBrightnessChanged','issi(iiii)','45','eDP-1','Pantalla del portátil','0','0','0','1366','768');shot('brillo')
osd('microphoneVolumeChanged','i','80');shot('micro')
osd('showText','ss','x','Panel táctil: no');shot('texto')
osd('keyboardBrightnessChanged','i','50');osd('wifiEnabledChanged','b','true');osd('hide')
print('HOST',run('busctl','--user','get-property','org.kde.StatusNotifierWatcher','/StatusNotifierWatcher','org.kde.StatusNotifierWatcher','IsStatusNotifierHostRegistered').stdout.strip())
clip=lambda:run('qdbus6','org.kde.klipper','/klipper','org.kde.klipper.klipper.getClipboardContents').stdout.rstrip('\n')
def copy(text,*a):return subprocess.Popen(['wl-copy','--foreground',*a,text],stdin=subprocess.DEVNULL)
a=copy('hola ñandú');time.sleep(1.2);print('copiado',repr(clip()));a.terminate();time.sleep(1.5);print('cerrado el programa, pegar da',repr(run('wl-paste','-n').stdout))
s=copy('secreto-123','--sensitive');time.sleep(1.2);print('secreto: klipper dice',repr(clip()));s.terminate();time.sleep(1.5);print('al cerrarlo, pegar da',repr(run('wl-paste','-n').stdout))
print('poner',run('qdbus6','org.kde.klipper','/klipper','org.kde.klipper.klipper.setClipboardContents','puesto').returncode);time.sleep(.8);print(repr(run('wl-paste','-n').stdout),repr(clip()))
png=subprocess.Popen(['wl-copy','--foreground','--type','image/png'],stdin=open('/tmp/fotos/vol60.png','rb'));time.sleep(1.5);png.terminate();time.sleep(1.5);r=subprocess.run(['wl-paste','-t','image/png'],capture_output=True).stdout;print('imagen vuelve',len(r)==os.path.getsize('/tmp/fotos/vol60.png'),len(r))
print('CPU isla en reposo',end=' ');f=lambda:sum(map(int,open(f'/proc/{p.pid}/stat').read().split()[13:15]));x=f();time.sleep(4);print((f()-x)/4,'%')
print('isla viva',p.poll());print(open('/tmp/fotos/isla.log').read()[-1500:])
