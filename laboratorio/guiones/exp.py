import sys,os
from PyQt6.QtWidgets import *
from PyQt6.QtTest import QTest
app=QApplication(['v']);n=[0]
class W(QWidget):
    def paintEvent(s,e):n[0]+=1
w=W();w.show();QTest.qWait(1000);a=n[0];w.update();QTest.qWait(300);w.update();QTest.qWait(300);print(app.platformName(),w.windowHandle().isExposed(),a,n[0],flush=True)
import subprocess;print(subprocess.run(['qdbus6','org.kde.KWin','/KWin','supportInformation'],capture_output=True,text=True,timeout=8).stdout[-900:],flush=True);os._exit(0)
