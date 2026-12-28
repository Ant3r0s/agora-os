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
import correo_luego as L,agenda_motor,lazos
from PyQt6.QtWidgets import QMenu
from datetime import datetime,timedelta
said=[];L.tell=lambda a,b:said.append((a,b))
alta('buena');print('entra',wait(lambda:w.pile.currentWidget() is w.body));wait(lambda:w.busy<1)
box=F.comun if hasattr(F,'comun') else None;a=sh.accounts[0];sent0=len(box.sent)
def flat(rows,p=''):
    out=[]
    for r in rows:
        if r is None:continue
        out+= flat(r[1],p+r[0]+' > ') if isinstance(r[1],list) else [(p+r[0],r[1])]
    return out
menus=[];C.under=lambda b,rows:menus.append(flat(rows))
print('horas',[n for n,_ in L.times(datetime(2026,12,28,10,0))],[n for n,_ in L.times(datetime(2026,12,27,20,0))])
print('entiende',L.said(L.understand('mañana a las 9')),L.understand('ayer'),L.understand('patata'))
sh.write({'para':'ana@x.es','asunto':'Presupuesto','texto':'¿Te va bien el jueves?'});e=sh.windows[-1]
e.later();print([n for n,_ in menus[-1]]);dict(menus[-1])['Avisarme si no contestan > En 2 días']();print(e.b_later.text());pic('1-escribir',e)
dict(menus[-1])['Mañana, a las 9:00']();QTest.qWait(300)
q=L.everything();print('en cola',[(r['tipo'],r['titulo'],r['espera']) for r in q],'enviados',len(box.sent)-sent0,'borradores',len(casa.read_json(C.DRAFTS,[])),oct(L.FILE.stat().st_mode)[-3:],'lugar',any('Para luego' in (b.accessibleName() or b.text()) for b in w.places.parentWidget().findChildren(C.Renglon)))
w.waiting();print([n for n,_ in menus[-1]]);pic('2-luego')
L.run();print('aún no',len(box.sent)-sent0)
real=M.Cuenta.send;boom=[1]
def flaky(s,m):
    if boom:boom.pop();raise M.Problema('No se ha enviado: sin red')
    return real(s,m)
M.Cuenta.send=flaky;T=time.time()+2*86400
L.run(T);r=L.everything('envio')[0];print('falla y reintenta',r['estado']=='',r['at']>T,said[-1:],len(box.sent)-sent0)
L.run(T+700);print('sale',len(box.sent)-sent0,[(r['tipo'],r['para']) for r in L.everything()],said[-1:],list(L.OUT.glob('*')))
L.run(T+800);print('no repite',len(box.sent)-sent0)
W_=L.everything('espera')[0];L.run(W_['at']+10);print('nadie contesta',said[-1:]);n=len(said);L.run(W_['at']+700);print('una vez',len(said)==n)
L.wait_for(a.address,'<x1@y>','Ana <ana@x.es>','Presupuesto',2,time.time()-5000)
box.add('INBOX',F.letter('Ana <ana@x.es>','Re: Presupuesto','Sí, perfecto'));a.sync('INBOX');n=len(said);L.run();print('contestado',[r['tipo'] for r in L.everything() if r.get('desde',0)<time.time()-4000],len(said)==n)
# a medias: no se repite
sh.write({'para':'ana@x.es','asunto':'Dudoso','texto':'x'});e=sh.windows[-1];e.send(time.time()+5);QTest.qWait(200)
with L._book() as rows:
    for x in rows:
        if x['titulo']=='Dudoso':x['estado']='saliendo';x['reclamado']=time.time()-2000
n=len(box.sent);L.run(time.time()+100);L.run(time.time()+200);print('duda',len(box.sent)==n,said[-1:])
w.waiting();edit=next(f for t_,f in menus[-1] if 'Dudoso' in t_ and 'Volver' in t_);edit();QTest.qWait(200);print('vuelve a escribir',sh.windows[-1].lines['asunto'].text());sh.windows[-1].forget();sh.windows[-1].close()
# recordar y llevar
w.go(a,'INBOX');wait(lambda:w.busy<1);k=next(i for i,r in enumerate(w.model.items) if 'Presupuesto' in r['asunto']);w.list.selectionModel().setCurrentIndex(w.model.index(k),w.list.selectionModel().SelectionFlag.ClearAndSelect);QTest.qWait(1200)
w.reader.more();names=[n for n,_ in menus[-1]];print([n for n in names if 'Record' in n or 'Llevar' in n]);dict(menus[-1])['Recordármelo > Dentro de una hora']();L.run(time.time()+4000);print(said[-1:])
lazos.une(w.reader.thing(),('persona','p1','Ana Prueba'));w.reader.dress_ties();pic('3-unido');print('unido',[b.text() for b in w.reader.ties.findChildren(C.QPushButton)])
dict(menus[-1])['Llevar a > Una cita con esto']();QTest.qWait(200)
F.comun.add('Enviados',F.letter('yo <yo@localhost.test>','Una duda','¿Me lo mandas?'));print('sin respuesta',L.unanswered([a]))
w.rail_menu();print('menú estrecho',any('Para luego' in n for n,_ in menus[-1]))
print('errores',len(bad),flush=True);os._exit(0)
