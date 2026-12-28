import os,subprocess,sys,time
sys.path[:0]=['/tmp/caja',os.path.expanduser('~/.local/share/nimbo-centro'),os.path.expanduser('~/.local/share/taller')]
import foto,antideslumbra as A;from bridge import run;from PIL import Image
def q(what,name):
    r=subprocess.run(['busctl','--user','call','org.kde.KWin','/Effects','org.kde.kwin.Effects',what,'s',name],capture_output=True,text=True);return (r.stdout or r.stderr).strip()[:90]
M=os.environ.get('P','');A.install()
print('modo',M,flush=True)
if 'esquinas' in M:print('carga esquinas',q('loadEffect','kwin4_effect_shapecorners'))
for _ in range(40):
    if 'Call' not in q('isEffectLoaded',A.NAME):break
    time.sleep(.25)
if 'sola' in M:print('quita esquinas',q('unloadEffect','kwin4_effect_shapecorners'))
if 'noche' in M:print('carga noche',q('loadEffect',A.NAME))
print('ESTADO esquinas',q('isEffectLoaded','kwin4_effect_shapecorners'),'| noche',q('isEffectLoaded',A.NAME),flush=True)
code='''
from PyQt6.QtWidgets import *;from PyQt6.QtCore import *
a=QApplication(['x']);a.setDesktopFileName('org.nimbo.Musica');w=QWidget();w.setWindowTitle('viva');w.resize(500,300);C=['#902020','#209020','#202090'];n=[0]
def t():
    w.setStyleSheet('background:'+C[n[0]%3]);print(n[0]%3,file=open('/tmp/color','w'),flush=True);n[0]+=1
t();q=QTimer();q.timeout.connect(t);q.start(1500);w.show();a.exec()'''
p=subprocess.Popen(['python3','-c',code]);time.sleep(2.2)
N={0:'rojo',1:'verde',2:'azul'}
def name(px):
    if max(px)<40:return 'negro%s'%(px,)
    return {0:'azul',1:'verde',2:'rojo'}[px.index(max(px))]   # GPU=1 cambia rojo y azul
def look(n,where):
    want=N[int(open('/tmp/color').read())];foto.shot(n,'Virtual-0');im=Image.open(f'/tmp/fotos/{n}.png').convert('RGB');after=N[int(open('/tmp/color').read())]
    return f"{'/'.join(dict.fromkeys((want,after)))}->"+','.join(name(im.getpixel(w)) for w in where)
def serie(tag,where):
    out=[]
    for k in range(5):time.sleep(1.0);out.append(look(f'{tag}{k}',where))
    print(tag,'real->pantalla',out,flush=True)
F="const w=workspace.windowList().find(w=>String(w.caption)==='viva');"
run(F+"w.frameGeometry={x:100,y:100,width:500,height:330};return 1;");serie('marco',[(300,300)])
run(F+"w.noBorder=true;w.frameGeometry={x:30,y:40,width:1200,height:600};return 1;");serie('grande',[(300,300),(1150,600),(60,60)])
run(F+"w.minimized=true;return 1;");time.sleep(1);run(F+"w.minimized=false;w.frameGeometry={x:30,y:40,width:700,height:500};return 1;");serie('vuelve',[(300,300),(700,500)])
if 'noche' in M:print('quita',q('unloadEffect',A.NAME));serie('sinfiltro',[(300,300),(700,500)])
p.kill()
