import sys,os,time,json,subprocess
from pathlib import Path
H=Path.home();B=H/'.local/share/nimbo-centro';sys.path[:0]=[str(B),str(H/'.local/share/taller')]
import faulthandler;faulthandler.enable()
import casa,vitral,lazos
import notas as N,contactos as C,notas_motor as M,contactos_motor as K,agenda_motor as G
subprocess.run(['rm','-rf',*(str(H/'.local/share'/x) for x in('nimbo-agenda','nimbo-lazos','nimbo-contactos')),str(M.folder())])
from datetime import datetime as D,timedelta as T
from PyQt6.QtTest import QTest
from PyQt6.QtCore import Qt,QTimer,QPoint
from PyQt6.QtGui import QIcon,QImage
from PyQt6.QtWidgets import QApplication
bad=[]
def oops(*a):
    import traceback;print('ERROR');traceback.print_exception(*a);bad.append(1);sys.stdout.flush()
sys.excepthook=oops
app=QApplication(['a']);app.setQuitOnLastWindowClosed(False);QIcon.setThemeName('ÁgoraGlass');vitral.choose(os.environ.get('HORA') or 'noche');vitral.install(app)
lazos._run=lambda a:print('LANZA',[str(x)[-110:] for x in a[1:]],flush=True)
def pic(w,n):QTest.qWait(350);w.grab().save(f'/tmp/fotos/{n}.png')
app.setDesktopFileName(N.APP)
M.save({'titulo':'Ideas','texto':'# Ideas\nUna cosa **importante** y https://example.com/x\n> cita','color':'mar'})
M.save({'titulo':'Compra','texto':'- [ ] pan\n- [x] leche\n- [ ] huevos','color':'verde','fija':True})
sh=app.shell=N.Programa(app);w=sh.open([]);QTest.qWait(500)
print('lista',[r['titulo'] for r in w.list.rows.items],w.title.text())
b=w.hoja.document().firstBlock();r=w.hoja.blockBoundingGeometry(b).translated(w.hoja.contentOffset())
QTest.mouseClick(w.hoja.viewport(),Qt.MouseButton.LeftButton,pos=QPoint(int(r.x())+20,int(r.center().y())));print('casilla',repr(b.text()))
c=w.hoja.textCursor();c.movePosition(c.MoveOperation.End);w.hoja.setTextCursor(c);w.hoja.setFocus();QTest.keyClick(w.hoja,Qt.Key.Key_Return);QTest.keyClicks(w.hoja,'queso');QTest.qWait(1000);print('guardada',M.one(w.note['id'])['texto'].splitlines())
im=QImage(400,300,QImage.Format.Format_RGB32);im.fill(Qt.GlobalColor.cyan);w.hoja.photo.emit(im);QTest.qWait(900);print('foto',w.fotos.now,w.fotos.isVisible())
lazos.une(('nota',w.note['id'],'Compra'),('web','https://example.com','Receta de tarta'));w.dress_note();pic(w,'nota')
sh.order(json.dumps({'nueva':{'titulo':'De un correo','texto':'hola'},'une':['correo','<a@b>','Asunto X']}));QTest.qWait(300);print('unida',[x['titulo'] for x in lazos.de('nota',w.note['id'])],w.title.text())
w.title.setText('Otro nombre');w.keep();print('nombre',Path(w.note['ruta']).name,sorted(p.name for p in M.folder().glob('*.md')))
p=Path(w.note['ruta']);p.write_text(p.read_text().replace('hola','desde fuera'));QTest.qWait(900);print('fuera',w.hoja.toPlainText())
w.floating();QTest.qWait(500);s=next(iter(w.loose.values()));print('flota',s.glass.isVisible(),s.glass.size());s.hoja.setPlainText('en flotante');QTest.qWait(1100);print('vuelve',w.hoja.toPlainText());s.glass.grab().save('/tmp/fotos/flota.png')
w.close();print('oculta',w.isVisible(),bool(sh.windows));s.glass.back.emit();QTest.qWait(300);print('de vuelta',w.isVisible(),w.loose)
w.remove(w.note);print('quita',len(M.everything()));w.aviso.fire();print('deshace',len(M.everything()),w.title.text())
w.hoja.selectAll();w.hoja.boxes();print('tarea',w.hoja.toPlainText());w.hoja.boxes();print('sin',repr(w.hoja.toPlainText()))
print(sh.door.Gesto('siguiente'),w.title.text());w.resize(420,560);pic(w,'nota_e');w.close();QTest.qWait(200)
app.setDesktopFileName(C.APP);day=D.now()
a=K.save({'nombre':'Ana Ruiz','correos':['ana@x.es'],'telefonos':['600 111 222'],'empresa':'Vidrios SL','cumple':f'{(day+T(days=3)).day}/{(day+T(days=3)).month}/1990','direccion':'Calle Mayor 1'})
for n in('Beto','Carla Pérez','Diego'):K.save({'nombre':n,'telefonos':'6001'})
u=G.save({'titulo':'Comer con Ana','inicio':day+T(days=1),'fin':day+T(days=1,hours=1)})
K.mails_with=lambda a,m=8:[{'ident':'<1>','asunto':'Lo del vidrio','fecha':time.time()-9000,'de':'ana@x.es','nombre':'Ana'}] if a else []
K.suggested=lambda:[{'nombre':'Eva','correos':['eva@x.es'],'veces':8}]
s2=C.Programa(app);w=s2.open([]);QTest.qWait(900);pic(w,'persona');print('persona',w.name.text(),len(w.dates.rows.items),len(w.mails.rows.items))
def go():
    d=app.activeModalWidget();d.rows[0][0].setChecked(True);d.keep()
QTimer.singleShot(900,go);w.suggest();QTest.qWait(1500);print('sugerida',[r['nombre'] for r in K.everyone()])
def ed():
    d=app.activeModalWidget();d.fields['cumple'].setText('99/99');d.keep();print('mal',d.said.text());d.fields['cumple'].setText('3/4');d.grab().save('/tmp/fotos/ficha2.png');d.keep()
QTimer.singleShot(600,ed);s2.order(json.dumps({'nueva':{'nombre':'Fede','correos':['f@x.es']},'une':['correo','<9>','Hola']}));QTest.qWait(1300);print('nueva',w.name.text(),w.fact.text().replace('\n','|'),[x['titulo'] for x in lazos.de('persona',w.who['id'])])
who=w.who;w.remove(who);w.aviso.fire();print('vuelve',w.name.text(),w.who['cumple']==who['cumple'])
w.resize(420,560);QTest.qWait(100);pic(w,'persona_e');vitral.choose('dia');vitral.paint(app);w.resize(980,680);w.show_one(a);w.dressed();QTest.qWait(300);pic(w,'persona_d')
print('errores',len(bad),flush=True);os._exit(0)
