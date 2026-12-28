import os,sys,subprocess,time
from PyQt6.QtWidgets import *
from PyQt6.QtTest import QTest
from PyQt6.QtDBus import *
a=QApplication(['x']);a.setDesktopFileName('org.a.Uno')
def see(tag):
    QTest.qWait(500)
    open('/tmp/s.js','w').write("for(const w of workspace.windowList())callDBus('org.t','/','org.t','P',w.caption+'='+w.desktopFileName+'|'+w.resourceClass);")
    got.clear();n=str(time.time());k=QDBusInterface('org.kde.KWin','/Scripting','org.kde.kwin.Scripting');i=k.call('loadScript','/tmp/s.js',n).arguments()[0]
    QDBusInterface('org.kde.KWin',f'/Scripting/Script{i}','org.kde.kwin.Script').call('run');QTest.qWait(400);print(tag,sorted(got),flush=True)
from PyQt6.QtCore import QObject,pyqtSlot,pyqtClassInfo
got=[]
@pyqtClassInfo('D-Bus Interface','org.t')
class R(QObject):
    @pyqtSlot(str)
    def P(s,t):got.append(t)
r=R();b=QDBusConnection.sessionBus();b.registerService('org.t');b.registerObject('/',r,QDBusConnection.RegisterOption.ExportAllSlots)
def w(t):
    x=QWidget();x.setWindowTitle(t);x.resize(300,200);x.show();return x
u=w('u');see('una')
a.setDesktopFileName('org.b.Dos');v=w('v');a.processEvents();see('dos, sin volver')
a.setDesktopFileName('org.a.Uno');see('tras volver')
a.setDesktopFileName('org.b.Dos');z=w('z');a.processEvents();a.setDesktopFileName('org.a.Uno');see('como hoy')
v.showMinimized();see('min');v.showNormal();see('norm');v.hide();v.show();see('reenseñada')
os._exit(0)
