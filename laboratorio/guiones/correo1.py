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
k=next(k for k,r in enumerate(w.model.items) if 'bloqueada' in r['asunto']);w.list.setCurrentIndex(w.model.index(k));wait(lambda:'Cuidado' in R.band_text.text());print(R.band_text.text());t=R.post.page.decode();print('limpio',not any(x in t.lower() for x in('<script','onload','refresh','<form','<input')),'csp sin http','http:' not in t.split('Content-Security-Policy')[1].split('>')[0]);pic('4-raro')
k=next(k for k,r in enumerate(w.model.items) if 'Novedades' in r['asunto']);w.list.setCurrentIndex(w.model.index(k));wait(lambda:'Novedades' in R.title.text() and R.msg);QTest.qWait(900);pic('5-boletin');px=[];R.view.page().runJavaScript('1',lambda v:px.append(v))
w.archive();print('archiva',wait(lambda:F.box.f['Archivo']),len(w.model.items));wait(lambda:w.busy<1);w.aviso.fire();print('deshace',wait(lambda:not F.box.f['Archivo'] and any('Novedades' in r['asunto'] for r in w.model.items)),len(w.model.items))
w.find.setText('viaje número 7');print('busca aquí',len(w.model.items));w.find.setText('taller@perez');w.search();print('busca servidor',wait(lambda:'servidor.' in w.said.text()),w.said.text());w.find.setText('')
F.box.add('INBOX',F.letter('Nuevo <n@n.es>','Recién llegado','hola'));w.sync();print('nuevo',wait(lambda:w.model.items[0]['asunto']=='Recién llegado'))
k=next(k for k,r in enumerate(w.model.items) if 'caldera' in r['asunto']);w.list.setCurrentIndex(w.model.index(k));wait(lambda:R.msg and 'caldera' in R.title.text() and R.now);QTest.qWait(300);R.reply(False);e=sh.windows[-1];print('responde',e.lines['para'].text(),'|',e.lines['asunto'].text(),'|',repr(e.text.toPlainText()[:90]))
e.text.setPlainText('Vale, el viernes. Añado señal.\n'+e.text.toPlainText());(H/'nota ñ.txt').write_text('nota');e.attach([str(H/'nota ñ.txt')]);pic('6-escribe',e);e.save();print('borrador',len(casa.read_json(C.DRAFTS,[])),oct(C.DRAFTS.stat().st_mode)[-3:])
e.send();QTest.qWait(300);w.aviso.fire();print('arrepentido',not F.box.sent and isinstance(sh.windows[-1],C.Escribir),sh.windows[-1].files);e=sh.windows[-1];e.send();print('enviado',wait(lambda:F.box.sent),F.box.sent and F.box.sent[0][0]);m=M.parse(F.box.sent[0][1]);print(M.head(m,'In-Reply-To'),M.head(m,'References'),[f[1] for f in M.pieces(m)[2]],'Bcc' in m);print('en Enviados',wait(lambda:F.box.f['Enviados']),'borradores',wait(lambda:casa.read_json(C.DRAFTS,[])==[]))
wait(lambda:w.busy<1);print('en la conversación',wait(lambda:len(a.talk('<a1@perez.es>'))==3))
sh.open(['mailto:ana@x.es?subject=Hola%20t%C3%BA&body=Uno&attach=/etc/passwd']);e=sh.windows[-1];print('mailto',e.lines['para'].text(),e.lines['asunto'].text(),e.files);e.sent=True;e.close()
(M.STATE).unlink(missing_ok=True);said=[];M.subprocess.run=lambda a,**k:said.append(a[-2:]);M.look();F.box.add('INBOX',F.letter('Ana <a@a.es>','Oye <b>','hola'));M.look();M.look();print('avisos',said,M.STATE.read_text())
w.unread();wait(lambda:w.busy<1);w.star(True);wait(lambda:w.busy<1);w.junk();print('basura',wait(lambda:F.box.f['Spam']))
print('errores',len(bad),flush=True);os._exit(0)
