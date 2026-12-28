"""Lo que llega al arrastrar de Ágora a otro programa, según cómo se lea."""
import os,sys,subprocess,time,threading
sys.path[:0]=[os.path.expanduser('~/.local/share/nimbo-centro'),os.path.expanduser('~/.local/share/taller'),'/tmp/caja']
R='''
import sys
from PyQt6.QtWidgets import *;from PyQt6.QtCore import *
class W(QWidget):
    def dragEnterEvent(s,e):e.acceptProposedAction()
    def dragMoveEvent(s,e):e.accept()
    def dropEvent(s,e):
        m=e.mimeData();print('formatos',m.formats());print('urls',m.urls());print('crudo',bytes(m.data('text/uri-list')));print('texto',m.text());print('gnome',bytes(m.data('x-special/gnome-copied-files')),flush=True);e.accept()
a=QApplication(['x']);w=W();w.setAcceptDrops(True);w.setWindowTitle('B');w.resize(400,300);w.show();QTimer.singleShot(20000,a.quit);a.exec()'''
from PyQt6.QtWidgets import *;from PyQt6.QtCore import *;from PyQt6.QtGui import *;from PyQt6.QtTest import QTest
import raton,archivos_piezas as P
a=QApplication(['x']);w=QWidget();w.setWindowTitle('A');w.resize(300,300);w.show();open('/tmp/uno.txt','w').write('x')
def press(e):
    def go():
        d=QDrag(w);d.setMimeData(P.parcel(['/tmp/uno.txt']));print('resultado',d.exec(Qt.DropAction.CopyAction|Qt.DropAction.MoveAction),flush=True)
    QTimer.singleShot(0,go)
w.mousePressEvent=press
b=subprocess.Popen(['python3','-u','-c',R],stderr=subprocess.STDOUT);QTest.qWait(2500)
from bridge import run
def bg(f):
    o=[];t=threading.Thread(target=lambda:o.append(f()));t.start()
    while t.is_alive():QTest.qWait(10)
    return o[0]
g=dict((r[0],r[1]) for r in bg(lambda:run("const o=[];for(const w of workspace.windowList()){if(['A','B'].includes(String(w.caption))){w.frameGeometry={x:w.caption=='A'?20:600,y:60,width:400,height:350};o.push([String(w.caption),1]);}}return o;")));QTest.qWait(500)
m=bg(raton.Raton);bg(lambda:m.drag((150,250),(800,250),lambda ms:time.sleep(ms/1000)));QTest.qWait(1500)
b.kill();os._exit(0)
