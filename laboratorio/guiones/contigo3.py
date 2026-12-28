import sys,os,json
from pathlib import Path
H=Path.home();B=H/'.local/share/nimbo-centro';sys.path[:0]=[str(B),str(H/'.local/share/taller')]
import faulthandler;faulthandler.enable()
from PyQt6.QtTest import QTest
from PyQt6.QtGui import QIcon,QTextCursor
from PyQt6.QtWidgets import QApplication
import casa,editor as E,vitral,contigo as C
app=QApplication(['v']);app.setDesktopFileName(E.APP);app.setQuitOnLastWindowClosed(False);QIcon.setThemeName('ÁgoraGlass');vitral.choose(os.environ.get('HORA') or 'noche');vitral.install(app)
f=H/'p.md';f.write_text('Uno\nDos malo\nTres\n');sh=E.Programa(app);w=sh.open([str(f)]);QTest.qWait(700);w=w or sh.windows[-1];t=w.tab();at=t.text.textCursor();at.setPosition(4);at.setPosition(12,QTextCursor.MoveMode.KeepAnchor);t.text.setTextCursor(at)
print('elegido',w.on_view()['seleccion']);print(w.do({'op':'proponer','texto':'Dos bueno','quien':'Claude'}));QTest.qWait(500);w.grab().save('/tmp/fotos/propuesta.png')
print('sin tocar',t.words()=='Uno\nDos malo\nTres\n');w.offer.take();print('aceptada',repr(t.words()));t.text.undo();print('deshecha',repr(t.words()));print('igual',w.do({'op':'proponer','texto':t.words(),'donde':'todo'}))
w.do({'op':'proponer','texto':'X','donde':'todo'});w.new();QTest.qWait(200);print('otra pestaña la retira',w.offer.isVisible())
import nimbo_mcp_servidor as M
now=[{'app':'org.nimbo.Terminal','titulo':'a - Terminal'}];asked=[];done=[]
M.centro=lambda m,*a:json.dumps(now[0]);C.do=lambda *a:done.append(a) or 'hecho';C.see=lambda a,t:{'app':a,'titulo':t,'texto':'hola'}
M.person=lambda q,d='':asked.append((q,d))
print('mira',M.aqui({'op':'mirar'}));print('escribe',M.aqui({'op':'escribir','texto':'ls'}),asked,done)
M.person=lambda q,d='':now.__setitem__(0,{'app':'org.nimbo.Terminal','titulo':'otra'})
for a in ({'op':'escribir','texto':'ls'},{'op':'pulsar','texto':'x'}):
    try:M.aqui(a);print('MAL')
    except Exception as e:print('NO:',e)
def no(*a):raise PermissionError('No')
M.person=no;n=len(done)
try:M.aqui({'op':'escribir','texto':'rm'})
except PermissionError:print('sin permiso no se hace',len(done)==n)
os._exit(0)
