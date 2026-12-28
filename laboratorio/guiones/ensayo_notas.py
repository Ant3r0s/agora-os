from datetime import datetime,timedelta
from PyQt6.QtTest import QTest
def antes(M):
    import notas_motor as A
    [A.save({'id':'','titulo':f'Nota {k}','texto':'# Hola\n- [ ] una\n- [x] dos'}) for k in range(3)]
    M.ask=lambda *a,**k:('no',{x[0]:'' for x in a[3]}) if len(a)>3 and a[3] else 'no';M.QFileDialog.getOpenFileName=staticmethod(lambda *a,**k:('',''));M.QFileDialog.getSaveFileName=staticmethod(lambda *a,**k:('',''));M.QFileDialog.getOpenFileNames=staticmethod(lambda *a,**k:([],''))
def ensayo(w):QTest.qWait(600)
