import os
from pathlib import Path
from PyQt6.QtTest import QTest
D=Path.home()/'visor';k=[0]
F=[f for f in(os.environ.get('Q') or 'foto 1.png,uno.pdf,cuentas.xlsx,paquete.zip,peli.mp4').split(',')]
def antes(M):
    M.QFileDialog.getOpenFileNames=staticmethod(lambda *a,**k:([],''));M.QFileDialog.getSaveFileName=staticmethod(lambda *a,**k:('',''))
def ensayo(w):
    for f in F:w.open_path(str(D/f),True);QTest.qWait(700)
    w.open_path(str(D/F[k[0]%len(F)]),True);k[0]+=1;QTest.qWait(500)
