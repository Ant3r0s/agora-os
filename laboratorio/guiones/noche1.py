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
look('1-antes');print('carga',q('org.kde.kwin.Effects.loadEffect','agora_antideslumbrante'),q('org.kde.kwin.Effects.isEffectLoaded','agora_antideslumbrante'));time.sleep(1.6);look('2-noche')
p=subprocess.Popen(['python3','-c',code,'org.nueva','#ffffff','#111']);time.sleep(2);look('3-nueva');p.kill()
print('quita',q('org.kde.kwin.Effects.unloadEffect','agora_antideslumbrante'));time.sleep(.8);look('4-despues')
for _ in range(6):q('org.kde.kwin.Effects.loadEffect','agora_antideslumbrante');time.sleep(.3);q('org.kde.kwin.Effects.unloadEffect','agora_antideslumbrante')
look('5-otra');print('kwin vivo',subprocess.run(['pgrep','-c','kwin_wayland'],capture_output=True,text=True).stdout)
for x in ps:x.kill()
