import os,subprocess,sys,time,threading,shutil
from pathlib import Path
sys.path[:0]=['/tmp/caja',os.path.expanduser('~/.local/share/nimbo-centro'),os.path.expanduser('~/.local/share/taller')]
import foto
H=Path.home();E=H/'.local/share/kwin/effects/agora_antideslumbrante';shutil.rmtree(E,ignore_errors=True);E.parent.mkdir(parents=True,exist_ok=True)
shutil.copytree(H/'.local/share/nimbo-centro/efecto-noche',E)
def q(*a):return subprocess.run(['qdbus6','org.kde.KWin','/Effects',*a],capture_output=True,text=True).stdout.strip()
code='''
from PyQt6.QtWidgets import *;from PyQt6.QtCore import *;import sys
a=QApplication(['x']);a.setDesktopFileName(sys.argv[1]);w=QLabel('<h1>Una web muy blanca</h1><p>Texto normal que se tiene que leer igual de bien.</p><p style="color:#1a5fb4">Un enlace</p>');w.setWindowTitle(sys.argv[1]);w.setStyleSheet('background:'+sys.argv[2]+';color:'+sys.argv[3]+';padding:20px');w.resize(500,300)
w.show();a.exec()'''
ps=[subprocess.Popen(['python3','-c',code,*x]) for x in (('org.blanca','#ffffff','#111'),('org.oscura','#16303c','#eee'),('org.gimp','#ffffff','#111'))]
time.sleep(2.5)
from bridge import run
print(run("workspace.windowList().filter(w=>w.normalWindow).forEach((w,k)=>{const n=String(w.caption);w.frameGeometry={x:n.includes('blanca')?20:n.includes('oscura')?560:300,y:n.includes('gimp')?420:60,width:500,height:300};});return workspace.windowList().map(w=>w.caption);"))
time.sleep(.6)
from PIL import Image
def look(n):
    p=foto.shot(n,'Virtual-0');im=Image.open(f'/tmp/fotos/{n}.png' if not p else p).convert('RGB');print(n,'blanca',im.getpixel((400,340)),'oscura',im.getpixel((900,340)),'gimp',im.getpixel((700,700)),flush=True)
q('org.kde.kwin.Effects.loadEffect','kwin4_effect_shapecorners');print('esquinas',q('org.kde.kwin.Effects.isEffectLoaded','kwin4_effect_shapecorners'))
import antideslumbra as A
print('pone',repr(A.sync(True)));time.sleep(1.5);look('1-con-esquinas');print('otra',repr(A.sync(True)),A.TRYING.exists())
# apretar: abrir, cerrar, minimizar, cambiar de tamaño, pantalla completa y poner y quitar a la vez
t=time.time();n=0
while time.time()-t<14:
    r=[subprocess.Popen(['python3','-c',code,f'org.n{k}','#ffffff','#111']) for k in range(3)];time.sleep(1)
    for k in range(4):
        run("workspace.windowList().filter(w=>w.normalWindow).forEach((w,k)=>{w.minimized="+('true' if k%2==0 else 'false')+";w.fullScreen=(k==="+str(k)+");w.frameGeometry={x:20+k*60,y:40+k*30,width:300+"+str(k*70)+",height:260+k*20};});return 1;")
        if k==1:A.ask('unloadEffect')
        if k==2:A.ask('loadEffect')
        time.sleep(.15)
    for x in r:x.kill()
    n+=1
run("workspace.windowList().forEach(w=>{if(w.normalWindow){w.minimized=false;w.fullScreen=false;}});return 1;");time.sleep(1);look('2-tras-apretar');print('vueltas',n,'kwin vivo',subprocess.run(['pgrep','-c','kwin_wayland'],capture_output=True,text=True).stdout.strip())
f=ps[0];run("workspace.windowList().forEach(w=>{if(String(w.caption).includes('blanca')){w.fullScreen=true;workspace.activeWindow=w;}});return 1;");time.sleep(1.2);look('3-llena');A.sync(False);print('quitado',A.ask('isEffectLoaded'))
for x in ps:x.kill()
