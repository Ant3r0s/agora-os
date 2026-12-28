# Control: ¿se puede capturar la pantalla aquí? ¿y enseñar el cambio de ventanas del propio KWin?
import subprocess,os,time,sys
from pathlib import Path
sys.path[:0]=[str(Path.home()/'.local/share/taller'),'/tmp/caja']
from PyQt6.QtWidgets import QApplication,QLabel
from PyQt6.QtTest import QTest
app=QApplication([]);ws=[]
for c in('#fa5','#5af'):w=QLabel('HOLA');w.resize(500,300);w.setStyleSheet('background:'+c);w.setWindowTitle(c);w.show();ws.append(w)
QTest.qWait(1000)
def alive():return subprocess.run(['qdbus6','org.kde.KWin','/KWin','org.kde.KWin.currentDesktop'],capture_output=True).returncode==0
i=subprocess.run(['qdbus6','org.kde.KWin','/KWin','supportInformation'],capture_output=True,text=True).stdout
print([l for l in i.splitlines() if 'OpenGL' in l or 'Compositing' in l][:8],flush=True)
if os.environ.get('P')=='tab':
    r=subprocess.run(['qdbus6','org.kde.kglobalaccel','/component/kwin','invokeShortcut','Walk Through Windows'],capture_output=True,text=True);print('alt tab',r.stderr[:200]);QTest.qWait(1500);print('viva',alive(),flush=True)
import foto
foto.shot('todo-Virtual-0');print('viva tras foto',alive(),flush=True);os._exit(0)
