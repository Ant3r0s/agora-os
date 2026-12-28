import base,sys,threading,subprocess
from PyQt6.QtTest import QTest
sys.path.insert(0,'/tmp/caja');import foto
def bg(fn):
    t=threading.Thread(target=fn);t.start()
    while t.is_alive():QTest.qWait(5)
APP="import sys;from PyQt6.QtWidgets import *;a=QApplication(['x']);a.setDesktopFileName(sys.argv[1]);w=QLabel('hola');w.setWindowTitle(sys.argv[1]);w.resize(400,300);w.show();a.exec()"
def va(h):
    T=QTest.qWait;w=h.windows[0];w.page('workspace');W='org.nimbo.web-web-whatsapp-com-04beb'
    w.pin('org.nimbo.Correo',True);w.pin('org.nimbo.Musica',True)
    for i in (W,'chatgpt','google-chrome','com.anthropic.Claude'):subprocess.Popen(['python3','-c',APP,i]);T(900)
    T(2500);print([ (i[0],i[3],i[6]) for i in w.dock.items if i]);bg(lambda:foto.shot('1-barra',w.output_name))
    w.page('apps');T(1800);bg(lambda:foto.shot('2-apps',w.output_name))
    return 50
base.go([('',va)])
