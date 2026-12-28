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
print('llega',wait(lambda:len(w.model.items)==27 and w.busy<1),len(w.model.items),[ (f['nombre'],f['papel'],f['sin_leer']) for f in sh.accounts[0].folders()],'permisos',oct(M.CONF.stat().st_mode)[-3:],'clave en disco','buena' in M.CONF.read_text());pic('2-lista')
a=sh.accounts[0];k=next(k for k,r in enumerate(w.model.items) if 'caldera' in r['asunto']);print('conversación',len(w.model.items[k]['todos']))
w.list.setCurrentIndex(w.model.index(k));R=w.reader;print('abre',wait(lambda:R.msg is not None),R.who.text(),'|',R.whom.text().replace('\n',' / '));wait(lambda:'\\Seen' in next(m for m in F.box.f['INBOX'] if m['uid']==R.now['uid'])['flags'],4)
R.show_one(R.talk[0]);wait(lambda:R.files);print('adjuntos',[f[1] for f in R.files]);html=[];R.view.page().toHtml(html.append);wait(lambda:html);pic('3-texto');R.save_all();print('descargas',sorted(p.name for p in casa.special('Descargas').glob('*')) )
s=w.on_view();print('ve',s['titulo'],'|',s['texto'][:150].replace('\n',' / '));n=len(sh.windows);print(w.do({'op':'contestar','texto':'Vale, el viernes me va bien.'}));e=sh.windows[-1];x=e.text.toPlainText();print('borrador',len(sh.windows)-n,e.lines['para'].text(),'|',e.lines['asunto'].text(),'|',x[:40].replace('\n',' / '),'cita','> ' in x,'enviado',len(F.box.sent),'hilo',bool(e.answer));e.sent=True;e.close()
print(w.do({'op':'borrador','para':'ana@x.es','asunto':'Hola','texto':'Qué tal'}));e=sh.windows[-1];print(e.lines['para'].text(),e.lines['asunto'].text(),'enviado',len(F.box.sent));e.sent=True;e.close();print('vacío',w.do({'op':'contestar','texto':''}));print('errores',len(bad),flush=True);os._exit(0)