from datetime import datetime,timedelta
from PyQt6.QtTest import QTest
def antes(M):
    import contactos_motor as A
    [A.save({'nombre':f'Persona {k}','correos':[f'p{k}@x.es'],'telefonos':['600000000'],'cumple':'1990-05-01'}) for k in range(3)]
    M.ask=lambda *a,**k:('no',{x[0]:'' for x in a[3]}) if len(a)>3 and a[3] else 'no';M.QFileDialog.getOpenFileName=staticmethod(lambda *a,**k:('',''));M.QFileDialog.getSaveFileName=staticmethod(lambda *a,**k:('',''));M.QFileDialog.getOpenFileNames=staticmethod(lambda *a,**k:([],''))
def ensayo(w):QTest.qWait(600)
