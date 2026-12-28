from pathlib import Path
from PyQt6.QtTest import QTest
D=Path.home()/'ed2'
def antes(M):
    D.mkdir(exist_ok=True);(D/'a.py').write_text('def a():\n    return 1\n'*5);(D/'b.md').write_text('# Hola\n')
    M.QFileDialog.getOpenFileNames=staticmethod(lambda *a,**k:([],''));M.QFileDialog.getSaveFileName=staticmethod(lambda *a,**k:('',''));M.QInputDialog.getInt=staticmethod(lambda *a,**k:(2,True));M.ask=lambda *a,**k:'no'
def ensayo(w):
    for f in('b.md','a.py'):w.open_path(str(D/f));QTest.qWait(200)
