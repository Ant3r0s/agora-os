import os,subprocess,sys,time,shutil
from pathlib import Path
sys.path[:0]=['/tmp/caja',os.path.expanduser('~/.local/share/nimbo-centro'),os.path.expanduser('~/.local/share/taller')]
import foto;from bridge import run;from PIL import Image
H=Path.home();E=H/'.local/share/kwin/effects/agora_antideslumbrante';shutil.rmtree(E,ignore_errors=True);E.parent.mkdir(parents=True,exist_ok=True)
SRC=Path('/tmp/caja/efecto-noche-prueba');shutil.copytree(SRC,E)
def q(*a):return subprocess.run(['qdbus6','org.kde.KWin','/Effects','org.kde.kwin.Effects.'+a[0],a[1]],capture_output=True,text=True).stdout.strip()
M=os.environ.get('P','')
if 'esquinas' in M:q('loadEffect','kwin4_effect_shapecorners')
else:q('unloadEffect','kwin4_effect_shapecorners')
if 'noche' in M:q('loadEffect','agora_antideslumbrante')
print('modo',M,'esquinas',q('isEffectLoaded','kwin4_effect_shapecorners'),'noche',q('isEffectLoaded','agora_antideslumbrante'))
code='''
from PyQt6.QtWidgets import *;from PyQt6.QtCore import *
a=QApplication(['x']);w=QWidget();w.setWindowTitle('viva');w.resize(500,300);C=['#c02020','#20c020','#2020c0'];n=[0]
def t():w.setStyleSheet('background:'+C[n[0]%3]);n[0]+=1
t();q=QTimer();q.timeout.connect(t);q.start(1500);w.show();a.exec()'''
p=subprocess.Popen(['python3','-c',code]);time.sleep(2.2)
def look(n):
    foto.shot(n,'Virtual-0');im=Image.open(f'/tmp/fotos/{n}.png').convert('RGB');return im.getpixel((400,300))
print('con marco  ',[look(f'a{k}') if not time.sleep(1.1) else 0 for k in range(4)])
run("const w=workspace.windowList().find(w=>String(w.caption)==='viva');w.noBorder=true;w.frameGeometry={x:30,y:40,width:1200,height:600};return 1;");time.sleep(1)
print('sin marco  ',[look(f'b{k}') if not time.sleep(1.1) else 0 for k in range(4)],'fuera de lo viejo',Image.open('/tmp/fotos/b3.png').convert('RGB').getpixel((1150,560)));p.kill()
