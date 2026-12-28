"""Un vídeo de mentira: ventana a pantalla completa que dice lo que reproduce. Órdenes por la entrada: play, pause, off, on, fin."""
import sys,os
from PyQt6.QtCore import QObject,pyqtProperty,pyqtClassInfo,QSocketNotifier,Qt
from PyQt6.QtDBus import QDBusConnection,QDBusAbstractAdaptor,QDBusMessage
from PyQt6.QtWidgets import QApplication,QLabel
app=QApplication(sys.argv);app.setDesktopFileName(sys.argv[2])
w=QLabel('PELÍCULA');w.setAlignment(Qt.AlignmentFlag.AlignCenter);w.setStyleSheet('background:#204a3a;color:white;font-size:60px')
@pyqtClassInfo('D-Bus Interface','org.mpris.MediaPlayer2.Player')
class P(QDBusAbstractAdaptor):
    s='Playing'
    @pyqtProperty(str)
    def PlaybackStatus(self):return self.s
    @pyqtProperty('QVariantMap')
    def Metadata(self):return {'xesam:title':'Una película','mpris:length':90000000}
o=QObject();p=P(o);b=QDBusConnection.sessionBus()
if sys.argv[3]=='mpris':b.registerObject('/org/mpris/MediaPlayer2',o);b.registerService('org.mpris.MediaPlayer2.chromium.instance%d'%os.getpid())
def said(*_):
    t=sys.stdin.readline().strip()
    if t in('play','pause'):
        p.s={'play':'Playing','pause':'Paused'}[t];m=QDBusMessage.createSignal('/org/mpris/MediaPlayer2','org.freedesktop.DBus.Properties','PropertiesChanged');m.setArguments(['org.mpris.MediaPlayer2.Player',{'PlaybackStatus':p.s},[]]);b.send(m)
    elif t=='off':w.showNormal()
    elif t=='on':go()
    else:os._exit(0)
def go():
    w.winId();w.windowHandle().setScreen(app.screens()[int(sys.argv[1])]);w.setGeometry(app.screens()[int(sys.argv[1])].geometry());w.showFullScreen()
n=QSocketNotifier(0,QSocketNotifier.Type.Read);n.activated.connect(said);go();app.exec()
