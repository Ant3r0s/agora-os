from pathlib import Path
from PyQt6.QtTest import QTest
def antes(M):
    from PyQt6.QtGui import QImage,QColor
    import fotos_motor as F
    P=Path.home()/'Pictures';P.mkdir(exist_ok=True)
    for i,c in enumerate(('#ff8f6b','#25c0c8','#f5b21d','#8a6af0')):
        im=QImage(900,600,QImage.Format.Format_RGB32);im.fill(QColor(c));im.save(str(P/f'IMG_202512{10+i}_120000.jpg'))
    P in F.folders() or F.add_folder(P);F.scan();M.ask=lambda *a,**k:('no',{x[0]:'' for x in a[3]}) if len(a)>3 and a[3] else 'no'
    M.QFileDialog.getExistingDirectory=staticmethod(lambda *a,**k:'');M.QFileDialog.getOpenFileName=staticmethod(lambda *a,**k:('',''))
    if hasattr(M.QFileDialog,'getOpenFileNames'):M.QFileDialog.getOpenFileNames=staticmethod(lambda *a,**k:([],''))
def ensayo(w):
    import os
    QTest.qWait(1200);print('fotos a la vista',len(w.wall.rows))
    if os.environ.get('Q'):w.open_row(0);QTest.qWait(500)
    elif w.wall.rows:w.wall.picks=set(w.wall.picks)|{0} if hasattr(w.wall,'picks') else None
    if os.environ.get('Q')=='2':
        w.back();rows=w.wall.picked(0) or [0]
        def walk(m,p=''):
            for a in m.actions():
                if a.menu():walk(a.menu(),p+a.text()+'>')
                elif a.isEnabled() and not a.isSeparator():print('menú',p+a.text());a.trigger();QTest.qWait(40)
        walk(w.menu(rows))
