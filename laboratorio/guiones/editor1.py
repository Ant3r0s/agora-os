import sys,os,time,json,subprocess
from pathlib import Path
H=Path.home();B=H/'.local/share/nimbo-centro';sys.path[:0]=[str(B),str(H/'.local/share/taller')]
import faulthandler;faulthandler.enable();faulthandler.dump_traceback_later(38,exit=True)
from PyQt6.QtTest import QTest
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon,QTextCursor
from PyQt6.QtWidgets import QApplication
bad=[]
def oops(*a):
    import traceback;print('ERROR');traceback.print_exception(*a);bad.append(1);sys.stdout.flush()
sys.excepthook=oops
import casa,editor as E,editor_motor as M,vitral
app=QApplication(['v']);app.setDesktopFileName(E.APP);app.setQuitOnLastWindowClosed(False);QIcon.setThemeName('ÁgoraGlass')
vitral.choose(os.environ.get('HORA') or 'noche');vitral.install(app);casa.run=lambda a:print('LANZA',[str(x)[-40:] for x in a]);E.ask=lambda *a,**k:'tirar'
D=H/'ed';subprocess.run(['rm','-rf',str(D),str(M.STORE),str(E.LOOSE)]);D.mkdir()
PY='#!/usr/bin/env python3\n"""Doc\nlarga."""\nimport os\n\n\nclass Caldera:\n    """La caldera."""\n    grados = 21\n\n    def enciende(self, n=3):\n        # aquí empieza\n        for k in range(n):\n            print(f"grado {k} ñ 🎨", os.name)\n        return {"a": [1, 2, (3)]}\n'
(D/'uno.py').write_text(PY);(D/'uno.py').chmod(0o755);(D/'win.txt').write_bytes('hola\r\nseñal\r\n'.encode('cp1252'));(D/'nota.md').write_text('# Título\n\nHola **negrita** y [enlace](uno.py)\n\n- [x] hecho\n\n| a | b |\n|---|---|\n| 1 | 2 |\n');(D/'bin.dat').write_bytes(b'\0\1\2'*50);os.symlink('uno.py',D/'atajo.py')
def wait(fn,n=8):
    t=time.time()
    while time.time()-t<n:
        QTest.qWait(50)
        try:
            if fn():return True
        except Exception:pass
    print('  no llega',flush=True);return False
def pic(n):QTest.qWait(350);w.grab().save(f'/tmp/fotos/{n}.png')
sh=E.Programa(app);w=sh.open([str(D/'uno.py')+':9']);t=w.tab();print('abre',w.bar.count(),t.text.textCursor().blockNumber()+1,'color',wait(lambda:len(t.color.rows)>10),t.color.rows[13],repr(t.pad),t.sign);pic('1-codigo')
t.text.moveCursor(QTextCursor.MoveOperation.End);QTest.keyClicks(t.text,'x = (1,');QTest.keyClick(t.text,Qt.Key.Key_Backspace);print('marca','•' in w.bar.tabText(0),'guarda solo',wait(lambda:(D/'uno.py').read_text().endswith('x = (1')),oct((D/'uno.py').stat().st_mode)[-3:],'versiones',len(M.versions(D/'uno.py')))
t.go(11);QTest.keyClick(t.text,Qt.Key.Key_End);QTest.keyClick(t.text,Qt.Key.Key_Return);QTest.keyClicks(t.text,'pass');print('sangría',repr(t.text.textCursor().block().text()));t.text.undo();t.text.undo()
t.go(12);w.text().comment();print('descomenta',repr(t.text.document().findBlockByNumber(11).text()));t.text.comment();t.text.double();t.text.carry(1);t.text.carry(-1);t.text.shift(1);print(repr(t.text.document().findBlockByNumber(11).text()))
w.seek.begin(True);w.seek.what.setText('GRADO');print('busca',w.seek.count.text());w.seek.b_rule.click();w.seek.what.setText(r'(\w+)\.name');w.seek.put.setText(r'\1.nombre');w.seek.change_all();print('cambia','os.nombre' in t.words());pic('2-buscar');w.seek.what.setText('(');print(w.seek.count.text());w.seek.shut()
t.save();w.b_time.click();print('panel',w.old.list.count());w.old.list.setCurrentRow(w.old.list.count()-1);pic('3-versiones');w.old.back();print('vuelve',t.words()==PY);t.text.undo();print('y deshace',t.words()!=PY);w.b_time.click()
(D/'uno.py').write_text(PY+'# fuera\n') if t.save() else None;print('recarga',wait(lambda:t.words().endswith('# fuera\n')));E.conf(solo=False);t.put(t.words()+'mio');(D/'uno.py').write_text('otro\n');print('choque',wait(lambda:w.band.isVisible()));pic('4-choque');w.settle(True);print('lo mío',(D/'uno.py').read_text().endswith('mio'),any(M.version(v[0])=='otro\n' for v in M.versions(D/'uno.py')));E.conf(solo=True)
a=w.open_path(str(D/'win.txt'));a.put(a.words()+'añil\n');a.save();print('windows',(D/'win.txt').read_bytes());a.put(a.words()+'🎨');a.save();print('cambia de código',a.shape['code'],'🎨' in (D/'win.txt').read_text())
s=w.open_path(str(D/'atajo.py'));s.put('print(1)\n');s.save();print('enlace sigue',(D/'atajo.py').is_symlink(),(D/'uno.py').read_text());w.open_path(str(D/'bin.dat'));print('binario:',w.aviso.text.text())
m=w.open_path(str(D/'nota.md'));w.b_see.click();pic('5-markdown');w.open_path('/etc/hostname') if os.path.exists('/etc/hostname') else None;print('solo lectura',w.tab().text.isReadOnly())
w.new();QTest.keyClicks(w.text(),'lista de la compra');wait(lambda:casa.read_json(E.LOOSE,[]));n=w.bar.count();w.close();QTest.qWait(200);w=sh.open([]);print('vuelve lo suelto',w.tab().words(),w.tab().name(),n)
big='x = 1  # hola\n'*40000;(D/'grande.py').write_text(big);t0=time.time();g=w.open_path(str(D/'grande.py'));QTest.qWait(10);print('grande 560 KB en',round(time.time()-t0,2),'s');wait(lambda:len(g.color.rows)>39000,12);t0=time.time();QTest.keyClicks(g.text,'abcdefghij');print('10 letras en',round(time.time()-t0,2),'s');g.later.stop()
q=E.Rapido(w,D);wait(lambda:q.names);q.line.setText('nmd');print('rápido',q.list.item(0).text());print('errores',len(bad),flush=True);os._exit(0)
