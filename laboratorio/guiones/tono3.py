import sys,os,time
from pathlib import Path
H=Path.home();sys.path[:0]=[str(H/'.local/share/nimbo-centro'),str(H/'.local/share/taller')]
import casa,vitral,tono,notas,melodia
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication
import traceback
sys.excepthook=lambda *a:(print('ERROR'),traceback.print_exception(*a),sys.stdout.flush())
app=QApplication(['a']);app.setQuitOnLastWindowClosed(False);vitral.choose(os.environ.get('HORA') or 'noche');vitral.install(app)
for k,M in (('notas',notas),('musica',melodia)):
    tono.write({});sh=app.shell=M.Programa(app);w=sh.open([]);w.resize(1000,640);QTest.qWait(900)
    tono.write({'suena':True,'colores':[{'c':'#f07d1d','p':1.0}]});QTest.qWait(900);print(k,'manchas',len(sh.tono.rows),'fase',w.phase);w.grab().save(f'/tmp/fotos/{k}-Virtual-0.png')
    tono.write({});QTest.qWait(500);print(k,'vuelve',sh.tono.rows,flush=True)
os._exit(0)
