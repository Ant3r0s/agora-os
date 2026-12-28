import os,sys,time
os.environ['NIMBO_AO']='null'
H=os.path.expanduser;sys.path[:0]=[H('~/.local/share/nimbo-centro'),H('~/.local/share/taller')]
import melodia as A,vitral
from PyQt6.QtTest import QTest
from PyQt6.QtCore import Qt,QTimer
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication
def oops(*a):import traceback;print('ERROR');traceback.print_exception(*a);sys.stdout.flush()
sys.excepthook=oops
app=QApplication(['a']);app.setDesktopFileName(A.APP);app.setQuitOnLastWindowClosed(False);QIcon.setThemeName('ÁgoraGlass');vitral.choose('noche');vitral.install(app)
sh=app.shell=A.Programa(app);w=sh.open([]);said=[];o=w.say
w.say=lambda *a,**k:(print('DICE',a,flush=True),o(*a,**k))[1]
QTest.qWait(800);w.grab().save('/tmp/fotos/a.png')
t=time.time();w.go('youtube')
while not w.list.rows.items and time.time()-t<12:QTest.qWait(100)
print('lista',round(time.time()-t,1),'s',len(w.list.rows.items),w.fact.text(),flush=True);QTest.qWait(1500);w.grab().save('/tmp/fotos/a.png')
t=time.time();w.play_row(w.list.rows.items[2]);QTest.qWait(300);print('dice',w.who.text(),'| cola',len(sh.queue),sh.song['titulo']);w.grab().save('/tmp/fotos/b.png')
while not sh.sound.at and time.time()-t<20:QTest.qWait(100)
print('suena a los',round(time.time()-t,1),'s',sh.sound.at,w.who.text(),flush=True)
t=time.time()
while not A.motor.ready(sh.queue[sh.k+1]) and time.time()-t<20:QTest.qWait(100)
print('preparada tras',round(time.time()-t,1),flush=True)
t=time.time();sh.next()
while not sh.sound.at and time.time()-t<20:QTest.qWait(100)
print('siguiente a los',round(time.time()-t,1),'s',sh.song['titulo'],sh.sound.at,'fallos',sh.fails,flush=True);QTest.qWait(600)
s=sh.queue[sh.k];A.motor._ready[s['id']]=('https://a.googlevideo.com/no',0,time.time()+999);sh.load();print('dirección mala',bool(sh.quick));t=time.time()
while not sh.sound.at and time.time()-t<20:QTest.qWait(100)
print('se recupera a los',round(time.time()-t,1),sh.song['titulo'],'fallos',sh.fails);w.grab().save('/tmp/fotos/c.png');os._exit(0)
