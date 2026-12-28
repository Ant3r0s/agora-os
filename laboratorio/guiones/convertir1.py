"""Archivos: el menú «Convertir a», hacerlo, deshacerlo y el aviso. Y Ajustes, Pantallas con dos brillos, y Sistema."""
import base,os,subprocess,sys,threading,json
from pathlib import Path
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QMenu,QApplication
from PyQt6.QtCore import QPoint,QTimer
sys.path.insert(0,'/tmp/caja');import foto
T=QTest.qWait
def bg(fn):
    t=threading.Thread(target=fn);t.start()
    while t.is_alive():T(5)
D=Path.home()/'Convertir';D.mkdir(exist_ok=True)
for f in D.iterdir():f.unlink() if f.is_file() else __import__('shutil').rmtree(f)
from PyQt6.QtGui import QImage,QColor
def va(h):
    w=h.windows[0]
    for n,c in (('playa','#4fa3d8'),('monte','#5fae6a')):
        i=QImage(900,600,QImage.Format.Format_RGB32);i.fill(QColor(c));i.save(str(D/(n+'.png')))
    (D/'carta.txt').write_text('Hola, año nuevo');subprocess.run(['ffmpeg','-loglevel','error','-f','lavfi','-i','testsrc=duration=3:size=640x360:rate=25',str(D/'video.mp4')])
    import archivos;S=archivos.Shell if hasattr(archivos,'Shell') else None
    print([n for n in dir(archivos) if n[0].isupper() and 'Q' not in n][:40],flush=True)
    import luz
    luz.screens=lambda:[{'id':'portatil','nombre':'El portátil','valor':80},{'id':'HDMI-A-1','nombre':'La pantalla de fuera','valor':55}];sent=[];luz.put=lambda i,v:(sent.append((i,v)),i!='mala')[1]
    w.page('system');T(2500);p=w.pages.get('system');print('Sistema',type(p).__name__,flush=True)
    q=next((x for x in p.findChildren(object) if type(x).__name__=='Sistema'),p) if p else None
    if hasattr(q,'outside'):
        print('fuera visible',q.outside.isVisible(),q.outside.value(),q.light.value());q.outside.setValue(30);q.outside.sliderReleased.emit();T(1500);print('mandado',sent)
    bg(lambda:foto.shot('sistema',w.output_name))
    return 100
base.go([('',va)])
