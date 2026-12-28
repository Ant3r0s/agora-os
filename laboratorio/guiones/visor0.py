import sys,os
from pathlib import Path
H=Path.home();B=H/'.local/share/nimbo-centro';sys.path[:0]=[str(B),str(H/'.local/share/taller')]
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import *
import casa,visor as V,vitral
app=QApplication(['v']);app.setDesktopFileName(V.APP);app.setQuitOnLastWindowClosed(False)
class S:
    windows=[]
    def closing(s,w):pass
def t(n,w,act=False):
    w.show()
    if act:w.activateWindow()
    QTest.qWait(700);print(n,w.windowHandle().isExposed(),w.isActiveWindow(),w.size(),flush=True);w.hide();QTest.qWait(100)
t('pelado',QWidget());t('pelado2',QWidget())
vitral.choose('noche');vitral.install(app)
t('pelado vitral',QWidget());t('casa',casa.Ventana(S(),'x'));t('casa act',casa.Ventana(S(),'x'),True);t('visor',V.Ventana(S()));t('visor act',V.Ventana(S()),True)
t('visor2',V.Ventana(S()))
os._exit(0)
