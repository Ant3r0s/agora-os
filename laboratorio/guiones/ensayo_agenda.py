from datetime import datetime,timedelta
from PyQt6.QtTest import QTest
def antes(M):
    import agenda_motor as A
    n=datetime.now().replace(minute=0,second=0,microsecond=0)
    for k in range(4):A.save({'titulo':f'Cita {k}','inicio':(n+timedelta(hours=k*20)).isoformat()[:16],'fin':(n+timedelta(hours=k*20+1)).isoformat()[:16],'todo':0,'regla':'FREQ=WEEKLY' if k==1 else ''})
    M.ask=lambda *a,**k:('no',{x[0]:'' for x in a[3]}) if len(a)>3 and a[3] else 'no';M.QFileDialog.getOpenFileName=staticmethod(lambda *a,**k:('',''));M.QFileDialog.getSaveFileName=staticmethod(lambda *a,**k:('',''));M.QFileDialog.getOpenFileNames=staticmethod(lambda *a,**k:([],''))
def ensayo(w):QTest.qWait(600)
