import base,subprocess,os,json,time
from pathlib import Path
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication
B=Path.home()/'.local/share/nimbo-centro';(Path.home()/'Documentos').mkdir(exist_ok=True)
kids=[]
def shot(n):subprocess.run(['gdbus','call','--session','--dest','org.kde.KWin','--object-path','/org/kde/KWin/ScreenShot2','--method','org.freedesktop.DBus.Peer.Ping'],capture_output=True)
def go(app,name,*a):
    def f(h):kids.append(subprocess.Popen(['/usr/bin/python',str(B/app),*a]));QTest.qWait(3500);tell(h)
    return f
def tell(h):print('   ',[(m.get('app'),m.get('title')) for m in h.native.clients.values()],'delante',h.windows[0].here() if hasattr(h.windows[0],'here') else '',flush=True)
def bus(m,*a):return subprocess.Popen(['gdbus','call','--session','--dest','org.nimbo.Centro','--object-path','/Centro','--method','org.nimbo.Centro.'+m,*a],stdout=subprocess.DEVNULL)
def ir(x,t=4000):
    def f(h):bus('Ir',x);QTest.qWait(t);tell(h)
    return f
def hora(h):
    import vitral
    a=vitral.hour();bus('Ir','hora:'+('dia' if a!='dia' else 'noche'));QTest.qWait(1500);print('hora',a,'→',vitral.hour());bus('Ir','hora:'+a);QTest.qWait(900)
def pick(h):
    kids.append(subprocess.Popen(['/usr/bin/python',str(B/'elegir.py')]));QTest.qWait(3500)
    kids.append(subprocess.Popen(['gdbus','call','--session','--timeout','25','--dest','org.freedesktop.impl.portal.desktop.nimbo','--object-path','/org/freedesktop/portal/desktop','--method','org.freedesktop.impl.portal.FileChooser.SaveFile','/a/b','x','','Guardar el informe',"{'current_name':<'informe.pdf'>}"]));QTest.qWait(3500);tell(h)
    subprocess.run(['spectacle','-b','-n','-f','-o','/tmp/fotos/elegir.png'],timeout=12,capture_output=True)
def cam(n):
    def f(h):
        import sys,threading;sys.path.insert(0,'/tmp/caja');import foto
        t=threading.Thread(target=foto.shot,args=(n,));t.start()
        while t.is_alive():QTest.qWait(30)
    return f
base.go([('',go('ajustes.py','','sonido')),('',cam('ajustes')),('',go('reloj.py','')),('',cam('reloj')),('',hora),('',pick),('',cam('elegir')),('',lambda h:[k.terminate() for k in kids] and None)],200)
