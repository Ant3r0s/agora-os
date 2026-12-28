import sys,os
from pathlib import Path
H=Path.home();B=H/'.local/share/nimbo-centro';sys.path[:0]=[str(B),str(H/'.local/share/taller')]
os.environ['QTWEBENGINE_DISABLE_SANDBOX']='1'
import navegador as N
from PyQt6.QtTest import QTest
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication
QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
app=QApplication(['n']);app.setQuitOnLastWindowClosed(False);N.vitral.install(app)
import archivos;archivos.run=lambda a:print('LANZA',a,flush=True)
sh=N.Programa(app);w=sh.open(['about:blank']);QTest.qWait(1500)
for q in ('?continue=https%3A%2F%2Fwww.youtube.com%2Fsignin%3Fnext%3D%252F&x=1','?continue=https%3A%2F%2Fmalo.example%2F','?continue=javascript%3Aalert(1)',''):
    w.waiting.clear();w.tab.moved(N.QUrl('https://accounts.google.com/v3/signin/rejected'+q));QTest.qWait(200)
    print(w.band.isVisible(),w.band_text.text(),[x[0] for x in w.waiting[0][1]]);w.waiting[0][1][0][1]()
w.waiting.clear();w.tab.moved(N.QUrl('https://accounts.google.com/v3/signin/identifier'));print('normal, sin aviso',not w.waiting)
print('fin bien',flush=True);os._exit(0)
