import sys,os,time,json
from pathlib import Path
H=Path.home();B=H/'.local/share/nimbo-centro';sys.path[:0]=[str(B),str(H/'.local/share/taller')]
os.environ['QTWEBENGINE_DISABLE_SANDBOX']='1'
import faulthandler;faulthandler.enable()
import resource,navegador as N
from PyQt6.QtTest import QTest
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication
bad=[]
def oops(*a):
    import traceback;print('ERROR');traceback.print_exception(*a);bad.append(1)
sys.excepthook=oops
S=N.escudo;m0=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss;t=time.time();S.load().join();print('reglas',S.rules.count,'segundos',round(time.time()-t,1),'MB',(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss-m0)//1024)
R=S.rules
for u,h,f,third,k,want in (('https://securepubads.g.doubleclick.net/tag/js/gpt.js','securepubads.g.doubleclick.net','elpais.com',True,'script',1),('https://www.google-analytics.com/analytics.js','www.google-analytics.com','elpais.com',True,'script',1),('https://cdn.taboola.com/libtrc/x/loader.js','cdn.taboola.com','elmundo.es',True,'script',1),
  ('https://es.wikipedia.org/w/load.php?modules=startup','es.wikipedia.org','es.wikipedia.org',False,'script',0),('https://github.githubassets.com/assets/app.js','github.githubassets.com','github.com',True,'script',0),('https://mail.google.com/mail/u/0/','mail.google.com','mail.google.com',False,'xhr',0)):
    print('ok' if bool(R.blocks(u,h,f,third,k))==bool(want) else 'MAL',h,bool(R.blocks(u,h,f,third,k)))
t=time.time();[R.blocks(f'https://cdn{i}.sitio.com/a/b/c{i}.js?x=1','cdn.sitio.com','otra.es',True,'script') for i in range(500)];print('ms por petición',round((time.time()-t)*2,2))
QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
app=QApplication(['n']);app.setApplicationName('Navegador');app.setDesktopFileName(N.APP);app.setQuitOnLastWindowClosed(False);N.vitral.choose('noche');N.vitral.install(app)
sh=N.Programa(app)
for u in ('https://www.20minutos.es/','https://es.wikipedia.org/wiki/Madrid'):
    sh.take([u]);w=sh.normal()[-1];t=time.time()
    while time.time()-t<11:QTest.qWait(300)
    got=[];w.tab.view.page().runJavaScript("JSON.stringify([document.title.slice(0,50),document.body.innerText.length,document.images.length])",lambda v:got.append(v));QTest.qWait(700);print(u,got,w.b_shield.text(),'encendido',sh.shield.on)
w.grab().save('/tmp/fotos/l.png');print('errores',len(bad),flush=True);os._exit(0)
