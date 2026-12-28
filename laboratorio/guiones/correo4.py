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
wait(lambda:w.busy<1);print('una cuenta: añadir a la vista',w.b_add.isVisible(),'cabeceras',len(w.heads));pic('1-una')
w.b_add.click();print('alta',w.pile.currentWidget() is W,W.top.text(),W.b_back.isVisible())
W.lines['correo'].setText('ana@miempresa.es');print('empresa',W.lines['imap'].text(),W.b_help.isVisible());W.kind.setCurrentIndex(1);print('google',W.lines['imap'].text(),W.b_help.isVisible());QTest.qWait(200);pic('2-alta2')
W.b_back.click();print('ahora no',w.pile.currentWidget() is w.body)
w.b_add.click();alta('buena');print('repetida:',W.said.text())
W.lines['correo'].setText('dos@localhost.test');W.lines['clave'].setText('mala');W.lines['imap'].setText('localhost:1143');W.lines['smtp'].setText('localhost:1025');W.go();print('mala',wait(lambda:'no acepta' in W.said.text()),len(sh.accounts))
W.lines['clave'].setText('buena');W.go();print('dos',wait(lambda:len(sh.accounts)==2 and w.pile.currentWidget() is w.body),'a la vista',w.place[0].address);wait(lambda:w.busy<1);print('listas',[len(a.rows('INBOX')) for a in sh.accounts],'cabeceras',list(w.heads));pic('3-dos')
a,b=sh.accounts;import casa as K
C.ask=lambda *x,**y:('si',{'alias':'  Trabajo '}) if 'nombre corto' in x[2] else ('si',{'nombre':'David','firma':'Firma '+x[1][:3]})
w.rename(b);w.sign(a);w.sign(b);print('nombre',[h.text() for h in w.heads.values()])
sh.write({});e=sh.windows[-1];print('escribe desde',e.sender.currentText(),repr(e.text.toPlainText()));e.text.moveCursor(e.text.textCursor().MoveOperation.Start);e.text.insertPlainText('Hola');e.sender.setCurrentText(a.address);print('otra firma',repr(e.text.toPlainText()));e.text.setPlainText('mío');e.sender.setCurrentText(b.address);print('respeta lo mío',repr(e.text.toPlainText()))
e.lines['para'].setText('x@x.es');e.lines['asunto'].setText('p');C.ask=lambda *x,**y:'si';e.send();print('sale',wait(lambda:F.box.sent),b'dos@localhost' in F.box.sent[0][1].split(b'\n\n')[0].split(b'\r\n\r\n')[0])
w.fold(a);print('plegada',len(w.marks),[h.text() for h in w.heads.values()]);pic('4-plegada');w.fold(a);w.lift(b);print('primera',[x.address for x in sh.accounts],[c.get('alias') for c in M.accounts()])
F.box.add('INBOX',F.letter('N <n@n.es>','Para la que no miro','x'));wait(lambda:w.busy<1);w.go(b,'INBOX');wait(lambda:w.busy<1);w.others();print('la otra se entera',wait(lambda:any('no miro' in r['asunto'] for r in a.rows('INBOX'))))
print('menú',[r and r[0] for r in w.options(a)]);w.forget(a);print('quita',[x.address for x in sh.accounts],sorted(KEYS),a.file.exists(),w.place[0].address);wait(lambda:w.busy<1);print('cabeceras',len(w.heads))
print('errores',len(bad),flush=True);os._exit(0)