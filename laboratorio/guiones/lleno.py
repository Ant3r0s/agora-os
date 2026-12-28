import sys,os
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import *
app=QApplication([]);w=QWidget();w.resize(500,400);w.show();QTest.qWait(500);w.showFullScreen()
for t in(0,100,400):QTest.qWait(t);print('lleno',t,w.isFullScreen(),w.size())
w.showNormal()
for t in(0,100,400,1000):QTest.qWait(t);print('normal',t,w.isFullScreen(),w.size())
w.showFullScreen();w.showNormal();QTest.qWait(800);print('seguidos',w.isFullScreen(),flush=True);os._exit(0)
