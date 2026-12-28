import sys,os,time,json
from pathlib import Path
H=Path.home();B=H/'.local/share/nimbo-centro';sys.path[:0]=[str(B),str(H/'.local/share/taller')]
import faulthandler;faulthandler.enable()
import subprocess;subprocess.run(['rm','-rf',*(str(H/'.local/share'/x) for x in('nimbo-agenda','nimbo-lazos','nimbo-contactos'))])
import casa,vitral,lazos,agenda_motor as M,agenda as A
from datetime import datetime as D,timedelta as T
from PyQt6.QtTest import QTest
from PyQt6.QtCore import Qt,QTimer
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication
bad=[]
def oops(*a):
    import traceback;print('ERROR');traceback.print_exception(*a);bad.append(1);sys.stdout.flush()
sys.excepthook=oops
app=QApplication(['a']);app.setDesktopFileName(A.APP);app.setQuitOnLastWindowClosed(False);QIcon.setThemeName('ÁgoraGlass');vitral.choose(os.environ.get('HORA') or 'noche');vitral.install(app)
lazos._run=lambda a:print('LANZA',[str(x)[-90:] for x in a[1:]],flush=True)
def pic(w,n):QTest.qWait(350);w.grab().save(f'/tmp/fotos/{n}.png')
now=D.now();day=D(now.year,now.month,now.day)
for t,a,b,k in(('Desayuno con Ana',9,10,{}),('Reunión de equipo',10,11.5,{'regla':'FREQ=WEEKLY','sitio':'Sala 2'}),('Llamada larga con el cliente',10.5,12,{}),('Comer',14,15,{}),('Gimnasio',19,20.5,{'regla':'FREQ=WEEKLY;INTERVAL=2'}),('Cine',22,24.5,{})):M.save({'titulo':t,'inicio':day+T(hours=a),'fin':day+T(hours=b),'aviso':15,**k})
for n in range(1,9):M.save({'titulo':f'Cosa {n}','inicio':day+T(days=n*2%13,hours=8+n),'fin':day+T(days=n*2%13,hours=9+n)})
M.save({'titulo':'Vacaciones','inicio':day+T(days=2),'fin':day+T(days=6),'todo':True})
import contactos_motor as C;C.save({'nombre':'Leo','cumple':f'{(day+T(days=3)).day}/{(day+T(days=3)).month}/1990'})
sh=app.shell=A.Programa(app);w=sh.open([]);QTest.qWait(700);pic(w,'mes');print('día',len(w.list.rows.items))
w.fast.setText('cena con Marta el viernes a las 21');print(w.hint.text());w.quick();QTest.qWait(200);print('apunta',w.now_row and w.now_row['titulo'],w.day.weekday(),w.aviso.text.text())
uid=w.now_row['uid'];lazos.une(('cita',uid,'Cena con Marta'),('correo','<x@y>','Re: ¿cenamos?'));w.pick(w.list.now());pic(w,'unida')
w.turn();w.go(day.date());pic(w,'semana')
def fichar():
    d=app.activeModalWidget();print('ficha',type(d).__name__,d.title.text());d.grab().save('/tmp/fotos/ficha.png');d.title.setText('Médico');d.t1.setTime(__import__('PyQt6.QtCore').QtCore.QTime(17,0));d.keep()
QTimer.singleShot(500,fichar);sh.order(json.dumps({'nueva':{'frase':'','notas':'hola'},'une':['correo','<z@y>','Cita médica']}));QTest.qWait(1200)
m=next(r for r in M.search('Médico'));print('médico',m['inicio'][11:],m['fin'][11:],lazos.de('cita',m['uid'])[0]['titulo'])
r=w.now_row;w.remove(r);print('quita',M.one(r['uid']) is None);w.aviso.fire();print('vuelve',M.one(r['uid']) is not None)
from PyQt6.QtCore import QPoint
QTimer.singleShot(500,lambda:(print('arrastre',app.activeModalWidget().t1.time().toString(),app.activeModalWidget().t2.time().toString()),app.activeModalWidget().reject()))
W=w.week;x=int(40+(W.width()-42)/7*6.5);free=[W.y(h) for h in range(W.top,W.top+13)];y=int(W.y(16));QTest.mousePress(W,Qt.MouseButton.LeftButton,pos=QPoint(x,y));QTest.mouseMove(W,QPoint(x,int(W.y(17.5))));QTest.mouseRelease(W,Qt.MouseButton.LeftButton,pos=QPoint(x,int(W.y(17.5))));QTest.qWait(800)
print('gestos',w.hands().keys(),casa.HANDS.exists() and json.loads(casa.HANDS.read_text())['gestos']);print('gesto',sh.door.Gesto('siguiente'),w.day-day.date(),repr(sh.door.Gesto('nada')))
print(w.on_view()['texto'][:120].replace('\n','|'));w.turn();w.resize(420,600);pic(w,'estrecha');vitral.choose('dia');w.resize(1180,760);vitral.paint(app);w.dressed();pic(w,'dia')
w.close();QTest.qWait(100);print('manos fuera',not casa.HANDS.exists(),'errores',len(bad),flush=True);os._exit(0)
