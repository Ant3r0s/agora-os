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
print('todos',len(I()),len(a.rows('INBOX')),len(b.rows('INBOX')),'orden',all(I()[i]['fecha']>=I()[i+1]['fecha'] for i in range(len(I())-1)),'iguales',sorted(who(r) for r in I() if r['asunto']=='Para las dos'),'botón',w.marks['',''].text(),w.marks['',''].isChecked());pic('1-todos')
def idx(s,c=None):return next(i for i,r in enumerate(I()) if s in r['asunto'] and (c is None or who(r)==c))
def tap(*ks):
    w.list.clearSelection();m=w.list.selectionModel()
    for k in ks:m.setCurrentIndex(w.model.index(k),m.SelectionFlag.Select)
has=lambda box,f,s:any(s.encode() in m['raw'] or s in m['raw'].decode('utf8','replace') for m in box.f[f])
n=lambda box,f:len(box.f[f])
tap(idx('Reuni'));QTest.qWait(500);print('lee la suya',w.reader.account.address);pic('2-leyendo')
w.reader.reply(False);e=sh.windows[-1];print('contesta desde',e.sender.currentText());e.text.setPlainText('');e.dirty=False
C.ask=lambda *x,**y:'no';e.close();QTest.qWait(200)
sh.write({});e=sh.windows[-1];print('nuevo desde Todos',e.sender.currentText());e.close();QTest.qWait(200);C.ask=lambda *x,**y:'si'
A0,B0=n(F.comun,'INBOX'),n(D,'INBOX')
tap(idx('número 5','yo@'),idx('Factura','dos'));w.bin();wait(lambda:w.busy<1);print('borra de las dos',A0-n(F.comun,'INBOX'),B0-n(D,'INBOX'),n(F.comun,'Papelera'),n(D,'Papelera'),'factura en la suya',has(D,'Papelera','Factura'),has(F.comun,'Papelera','Factura'))
w.toast_undo() if hasattr(w,'toast_undo') else None
acts=[x for x in w.findChildren(C.casa.QPushButton) if x.text()=='Deshacer' and x.isVisible()];print('deshacer',len(acts));acts and acts[-1].click();QTest.qWait(300);wait(lambda:w.busy<1);print('vuelven',n(F.comun,'INBOX')==A0,n(D,'INBOX')==B0,n(F.comun,'Papelera'),n(D,'Papelera'))
wait(lambda:w.busy<1);w.sync();wait(lambda:w.busy<1);k=idx('Para las dos','dos');tap(k);w.archive();wait(lambda:w.busy<1);print('archiva solo la de dos',has(D,'Archivo','doble@'),has(F.comun,'Archivo','doble@'),[who(r) for r in I() if r['asunto']=='Para las dos'])
tap(idx('Reuni'));w.star(True);wait(lambda:w.busy<1);print('estrella',[bool(r.get('estrella')) for r in I() if 'Reuni' in r['asunto']],sum(bool(r.get('estrella')) for r in I()))
w.flag('\\Seen',False);wait(lambda:w.busy<1);print('sin leer',[bool(r.get('nuevo')) for r in I() if 'Reuni' in r['asunto']])
w.find.setText('reuni');QTest.qWait(200);print('busca',[who(r) for r in I()]);w.search();wait(lambda:w.busy<1);print('servidor',len(I()),w.said.text());w.find.clear();QTest.qWait(200)
w.older();wait(lambda:w.busy<1);print('antiguos',w.said.text())
D.add('INBOX',F.letter('N <n@n.es>','Recién llegado','x'));w.sync();wait(lambda:w.busy<1);print('llega',I()[0]['asunto'],who(I()[0]))
old=b.sync
def rota(*x,**y):raise M.Problema('No llego al servidor.')
b.sync=rota;w.sync();wait(lambda:w.busy<1);print('una falla:',w.said.text(),len(I())>5);b.sync=old;w.sync();wait(lambda:w.busy<1);print('se arregla:',repr(w.said.text()))
w.forget(b);wait(lambda:w.busy<1);print('queda una',[x.address for x in sh.accounts],('','') in w.marks,w.place[0].address)
print('errores',len(bad),flush=True);os._exit(0)