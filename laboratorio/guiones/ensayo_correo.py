import os,sys;sys.path.insert(0,'/tmp/caja')
from PyQt6.QtTest import QTest
def antes(M):
    import falso_correo as F,time;F.start();F.seed();m=M.motor
    m.keep_key=lambda a,k:None;m.key_of=lambda a:'buena';m.drop_key=lambda a:None
    m.save_accounts([{'correo':'yo@localhost.test','nombre':'D','imap':'localhost','imap_puerto':1143,'smtp':'localhost','smtp_puerto':1025,'sin_cifrar':True}]);M.WAIT=1
    M.ask=lambda *a,**k:('no',{'nombre':'','firma':'','clave':''}) if len(a)>3 and a[3] else 'no'
    M.QFileDialog.getOpenFileNames=staticmethod(lambda *a,**k:([],''));M.QFileDialog.getSaveFileName=staticmethod(lambda *a,**k:('',''))
def ensayo(w):
    QTest.qWait(1200)
    if hasattr(w,'model') and w.model.items:w.list.setCurrentIndex(w.model.index(next((k for k,r in enumerate(w.model.items) if 'caldera' in r['asunto']),0)));QTest.qWait(700)
