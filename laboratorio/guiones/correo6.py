import sys,os,time,json,subprocess
from pathlib import Path
H=Path.home();B=H/'.local/share/nimbo-centro';sys.path[:0]=['/tmp/caja',str(B),str(H/'.local/share/taller')]
os.environ['QTWEBENGINE_DISABLE_SANDBOX']='1'
import faulthandler;faulthandler.enable()
import falso_correo as F;F.start();F.seed()
import correo_motor as M,casa,correo as C,vitral
KEYS={};M.keep_key=lambda a,k:KEYS.__setitem__(a,k);M.key_of=lambda a:KEYS.get(a);M.drop_key=lambda a:KEYS.pop(a,None)
subprocess.run(['rm','-rf',str(M.DATA),str(M.CONF),str(C.DRAFTS)])
from PyQt6.QtTest import QTest
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication
bad=[]
def oops(*a):
    import traceback;print('ERROR');traceback.print_exception(*a);bad.append(1);sys.stdout.flush()
sys.excepthook=oops
QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
app=QApplication(['c']);app.setDesktopFileName(C.APP);app.setQuitOnLastWindowClosed(False);QIcon.setThemeName('ÁgoraGlass')
vitral.choose(os.environ.get('HORA') or 'noche');vitral.install(app);casa.run=lambda a:print('LANZA',[str(x)[-60:] for x in a],flush=True);C.WAIT=2
C.ask=lambda *a,**k:'si'
sh=C.Programa(app)
def wait(fn,n=12):
    t=time.time()
    while time.time()-t<n:
        QTest.qWait(60)
        try:
            if fn():return True
        except Exception:pass
    print('  no llega',flush=True);return False
def pic(n,x=None):QTest.qWait(500);(x or w).grab().save(f'/tmp/fotos/{n}.png')
w=sh.open([]);W=w.welcome;W.lines['correo'].setText('yo@gmail.com');pic('1-alta');print('google',W.b_help.isVisible(),W.lines['imap'].text())
def alta(key):
    W.lines['correo'].setText('yo@localhost.test');W.lines['nombre'].setText('David Prueba');W.lines['clave'].setText(key);W.lines['imap'].setText('localhost:1143');W.lines['smtp'].setText('localhost:1025')
    W.go()
old=M.Cuenta.__init__
def init(s,c):c['sin_cifrar']=True;old(s,c)
M.Cuenta.__init__=init
alta('mala');print('clave mala',wait(lambda:'no acepta' in W.said.text()));alta('buena');print('entra',wait(lambda:w.pile.currentWidget() is w.body))
wait(lambda:w.busy<1);print('con una no hay Todos',('','') not in w.marks)
D=F.cajas['dos@localhost.test']=F.Caja()
D.add('INBOX',F.letter('Jefa <jefa@tajo.es>','Reunión del lunes','A las diez',ident='<j1@tajo.es>'));D.add('INBOX',F.letter('Cliente <c@cli.es>','Factura pendiente','Adjunto'));D.add('INBOX',F.letter('Ana <ana@x.es>','Para las dos','hola',ident='<doble@x.es>'))
F.comun.add('INBOX',F.letter('Ana <ana@x.es>','Para las dos','hola',ident='<doble@x.es>'))
w.b_add.click();W.lines['correo'].setText('dos@localhost.test');W.lines['clave'].setText('buena');W.lines['imap'].setText('localhost:1143');W.lines['smtp'].setText('localhost:1025');W.go()
print('dos',wait(lambda:len(sh.accounts)==2 and w.pile.currentWidget() is w.body));wait(lambda:w.busy<1);a,b=sh.accounts;b.conf['alias']='Trabajo'
w.marks['',''].click();wait(lambda:w.busy<1);I=lambda:w.model.items;who=lambda x:x['cuenta'][:3]
wait(lambda:len([r for r in I() if r['asunto']=='Para las dos'])==2)

import vitral_piezas
a.conf['alias']='';b.conf['alias']='Trabajo de la delegación de Valencia'
D.f['Proyectos/Un nombre de carpeta larguísimo que no cabe']=[];w.act(b,lambda:b.folders(True),lambda _:w.draw_places());wait(lambda:w.busy<1)
def rail():
    QTest.qWait(250);bar=w.shelf.horizontalScrollBar();inner=w.shelf.widget().width();out=[x.text() for x in w.shelf.widget().findChildren(C.Renglon) if x.isVisible() and x.geometry().right()>w.shelf.viewport().width()]
    return 'columna',w.side.width(),'se mueve',bar.maximum(),'dentro',inner<=w.shelf.viewport().width(),'se salen',out
for W0,R0 in ((1240,170),(1240,130),(1240,320),(900,170),(740,140)):
    w.resize(W0,700);QTest.qWait(150);w.body.setSizes([R0,300,W0-R0-300]);print(W0,*rail());print('   ',[x.text() for x in w.heads.values()],[x.text() for x in w.marks.values() if 'Proy' in x.text() or 'Rec' in x.text()]);pic(f'{W0}-{R0}')
w.resize(560,640);QTest.qWait(300);print('estrecha',w.width(),w.side.isVisible(),w.b_rail.isVisible());pic('560')
got=[];C.under=lambda q,rows:got.append(rows);w.b_rail.click();r=got[0];print('menú',[x and x[0] for x in r]);print('  dentro',[x[0] for x in r[2][1]][:4])
r[2][1][1][1]();wait(lambda:w.busy<1);print('va a',w.place[0].address,w.place[1]);r[0][1]();wait(lambda:w.busy<1);print('todos',w.place==C.ALL)
w.resize(1240,700);QTest.qWait(200);print('ancha',w.side.isVisible(),w.b_rail.isVisible())
print('errores',len(bad),flush=True);os._exit(0)