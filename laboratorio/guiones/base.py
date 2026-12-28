import sys,os,time,threading
from pathlib import Path
B=Path.home()/'.local/share/nimbo-centro';sys.path[:0]=[str(B),str(Path.home()/'.local/share/taller')]
import faulthandler;faulthandler.enable()
import centro
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt,QTimer,QPointF,QPoint,QEvent
from PyQt6.QtGui import QIcon,QMouseEvent
from PyQt6.QtTest import QTest
def go(steps,gap=900):
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    app=QApplication(['centro']);app.setDesktopFileName('nimbo-centro');app.setQuitOnLastWindowClosed(False)
    QIcon.setThemeSearchPaths([str(Path.home()/'.local/share/icons'),'/usr/share/icons']);QIcon.setThemeName('ÁgoraGlass')
    if os.environ.get('HORA'):centro.vitral.choose(os.environ['HORA'])
    centro.vitral.install(app)
    def bad(*a):
        import traceback;print('ERROR');traceback.print_exception(*a);sys.stdout.flush()
    sys.excepthook=bad
    hub=centro.Hub(app);centro.inline_dialogs.install(app,hub)
    print('plataforma',app.platformName(),[(x.name(),x.geometry().getRect()) for x in app.screens()],'ventanas',len(hub.windows),flush=True)
    def run():
        print('ventanas',len(hub.windows),[(x.name(),x.geometry().getRect()) for x in app.screens()],flush=True)
        for name,fn in steps:
            try:
                extra=fn(hub)
            except Exception:bad(*sys.exc_info());extra=None
            QTest.qWait(extra or gap)
            if name:
                for w in hub.windows:w.grab().save(f'/tmp/fotos/{name}-{w.output_name}.png')
            print('ok',name,flush=True)
        os._exit(0)
    QTimer.singleShot(2500,run);app.exec()
