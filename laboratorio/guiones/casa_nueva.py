"""Cada programa nuevo, tocado de verdad con el teclado y el ratón simulados."""
import sys,os,json,time
B=os.path.expanduser('~/.local/share/nimbo-centro');sys.path[:0]=[B,os.path.expanduser('~/.local/share/taller')]
import casa,vitral
from PyQt6.QtWidgets import QApplication,QPushButton,QCheckBox,QComboBox
from PyQt6.QtTest import QTest
from PyQt6.QtCore import Qt
bad=[]
def oops(*a):
    import traceback;traceback.print_exception(*a);bad.append(1)
sys.excepthook=oops
app=QApplication(['x']);app.setQuitOnLastWindowClosed(False);vitral.install(app)
import ajustes_motor,calculadora,reloj,reloj_motor,llaves,llaves_motor,ajustes,bienvenida
casa.run=lambda a:print('  abre',[str(x).split('/')[-1] for x in a][-2:])
casa.hub_call=lambda *a:print('  Ágora',a) or True
for n in('kde',):setattr(ajustes.Ventana,n,staticmethod(lambda m:print('  KDE',m)))
w=calculadora.Programa(app).open();QTest.qWait(300)
for t in '12*3,5':QTest.keyClicks(w.line,t)
QTest.keyClick(w.line,Qt.Key.Key_Return);print('calc',w.out.text());QTest.mouseClick(w.pads['+'],Qt.MouseButton.LeftButton);QTest.mouseClick(w.pads['8'],Qt.MouseButton.LeftButton);QTest.mouseClick(w.pads['='],Qt.MouseButton.LeftButton);print('sigue',w.line.text(),w.out.text(),len(w.rows));w.b_units.click();w.swap();print('unidades',w.line.text(),w.out.text());w.copy();w.close()
reloj_motor.arm=lambda *a:None
w=reloj.Programa(app).open();QTest.qWait(300);w.edit('');w.what.setText('Prueba');w.days[0].click();w.save();QTest.qWait(500);print('alarmas',[(a['hora'],a['nombre'],a['dias']) for a in w.data['alarmas']])
w.go('temporizador');w.long.setText('0:02');w.own();QTest.qWait(600);print('cuenta',len(w.data['cuentas']));QTest.qWait(2400);print('suena',w.ringer.isVisible(),w.ringer.rows[:1]);w.space();print('calla',w.ringer.isVisible(),w.data['cuentas'])
w.go('cronometro');w.space();QTest.qWait(300);w.lap();w.space();print('crono',round(w.data['crono']['antes'],1),len(w.data['crono']['vueltas']));w.go('mundo');w.city('Asia/Tokyo',False);print('mundo',list(w.clocks));w.close()
class F:
    d={}
    def all(s):yield from list(s.d.items())
    def put(s,i,t):s.d[i]=t
    def get(s,i):return s.d.get(i)
    def drop(s,i):s.d.pop(i)
llaves_motor.store=F()
w=llaves.Programa(app).open();QTest.qWait(400);w.new();w.fields['titulo'].setText('Banco');w.b_make.click();key=w.fields['clave'].text();w.save();QTest.qWait(600);print('llave',[(r['titulo'],r['floja']) for r in w.rows],w.dirty());w.copy('clave');b=QApplication.clipboard();print('copiada',b.text()==key,bytes(b.mimeData().data('x-kde-passwordManagerHint')));w.forget();print('borrada',repr(b.text()));w.lock();print('cerrada',w.stack.currentIndex(),w.fields['clave'].text()=='');w.unlock();QTest.qWait(300);casa.ask=lambda *a,**k:'si';w.pick(w.rows[0]);QTest.qWait(300);w.drop();QTest.qWait(500);print('quitada',len(w.rows));w.aviso.fire();QTest.qWait(500);print('deshecha',len(w.rows));w.close()
w=ajustes.Programa(app).open();
for p in ajustes.PARTS:
    w.go(p[0]);QTest.qWait(450)
    for c in w.area.findChildren(QCheckBox)[:6]:c.click()
    QTest.qWait(150)
w.find.setText('cursor');QTest.qWait(200);w.first();w.resize(430,600);QTest.qWait(200);w.close()
w=bienvenida.Programa(app).open()
for k in range(8):QTest.qWait(350);w.next()
QTest.qWait(300);print('vista',bienvenida.FILE.exists());print('errores',len(bad),flush=True);os._exit(0)
