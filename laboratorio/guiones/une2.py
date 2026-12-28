from base import *
import subprocess
def ab(h):
    for t in ('uno','dos','tres'):
        subprocess.Popen(['python3','-c',f'''
import sys
from PyQt6.QtWidgets import *
from PyQt6.QtGui import *
a=QApplication(["x"]);a.setDesktopFileName("{t}");w=QTextEdit("{t}\\n"*8);w.setWindowTitle("Ventana {t}");w.resize(500,400);w.show();a.exec()''']);QTest.qWait(900)
    QTest.qWait(2500);return 300
def une(h):
    w=h.windows[0];v=w.pages['workspace'];ks=v.ids();print('claves',ks,flush=True);v.join(ks[0],ks[1]);QTest.qWait(1800);return 300
def tres(h):
    w=h.windows[0];v=w.pages['workspace'];ks=v.ids();v.join(ks[0],ks[2],'abajo');QTest.qWait(1800);return 300
def solo(h):
    import subprocess as s;s.run(['true']);return 200
def sol(h):
    w=h.windows[0];w.open_compa('claude');QTest.qWait(6500);return 200
go([('0',lambda h:1500),('1',ab),('2-dos',une),('3-tres',tres),('4-ia',sol)],500)
