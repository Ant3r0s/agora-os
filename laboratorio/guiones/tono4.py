import sys,os,traceback
from pathlib import Path
H=Path.home();sys.path[:0]=[str(H/'.local/share/nimbo-centro'),str(H/'.local/share/taller')]
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication
from PyQt6.QtTest import QTest
QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
import vitral,tono
P=os.environ['P'];M=__import__(P)
sys.excepthook=lambda *a:(print('ERROR'),traceback.print_exception(*a),sys.stdout.flush())
app=QApplication(['a']);app.setQuitOnLastWindowClosed(False);vitral.choose(os.environ.get('HORA') or 'noche');vitral.install(app)
class Sh:windows=[]
sh=M.Programa(app);w=sh.open(str(H)) if P=='archivos' else sh.open([])
w=w or [x for x in app.topLevelWidgets() if x.isVisible()][0];w.resize(1000,640);QTest.qWait(1500);w.grab().save(f'/tmp/fotos/antes-Virtual-0.png')
tono.write({'suena':True,'colores':[{'c':'#1be045','p':.6},{'c':'#f5b21d','p':.4}]});QTest.qWait(900);w.grab().save(f'/tmp/fotos/verde-Virtual-0.png')
tono.write({});QTest.qWait(700);w.grab().save(f'/tmp/fotos/luego-Virtual-0.png');print('listo',flush=True);os._exit(0)
