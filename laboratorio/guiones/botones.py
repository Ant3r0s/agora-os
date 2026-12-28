"""Pulsa todos los botones y todas las entradas de los menús del navegador y de Archivos."""
import sys,os,time,json,subprocess,traceback
from pathlib import Path
H=Path.home();B=H/'.local/share/nimbo-centro';sys.path[:0]=[str(B),str(H/'.local/share/taller')];os.environ['QTWEBENGINE_DISABLE_SANDBOX']='1'
import faulthandler;faulthandler.enable()
from PyQt6.QtWidgets import *
from PyQt6.QtCore import Qt,QPoint,QEvent
from PyQt6.QtTest import QTest
bad=[];seen=set();queue=[]
def oops(k,e,t):
    last=traceback.extract_tb(t)[-1];bad.append((k.__name__,str(e)[:140],Path(last.filename).name,last.lineno));print('ERROR',bad[-1],flush=True)
sys.excepthook=oops
def menu(self,*a):queue.append((where[0],self));return None
QMenu.exec=menu;QMenu.popup=menu;QDialog.exec=lambda s:0;where=['']
QMessageBox.question=staticmethod(lambda *a,**k:QMessageBox.StandardButton.No)
real=subprocess.Popen
class P(real):
    def __init__(s,a,*k,**w):
        if isinstance(a,list) and a[0] in('systemd-run','xdg-open','gtk-launch','google-chrome-stable','gio'):a=['true']
        super().__init__(a,*k,**w)
subprocess.Popen=P
which=os.environ.get('P') or 'navegador'
M=__import__(which)
QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts);app=QApplication(['n']);app.setDesktopFileName(M.APP);app.setQuitOnLastWindowClosed(False)
__import__('vitral').install(app)
(H/'Documentos').mkdir(exist_ok=True);[(H/'Documentos'/n).write_text('hola '+n) for n in('uno.txt','dos.md')]

import importlib.util
extra=Path('/tmp/caja/ensayo_'+which+'.py')
if extra.exists():
    s_=importlib.util.spec_from_file_location('e',extra);e_=importlib.util.module_from_spec(s_);s_.loader.exec_module(e_);M.ensayo=e_.ensayo
    if hasattr(e_,'antes'):e_.antes(M)
sh=app.shell=M.Programa(app)
def new():
    r=sh.open([]) if which!='archivos' else sh.open(str(H/'Documentos'))
    if which not in('archivos','navegador') and hasattr(M,'ensayo'):M.ensayo(r)
    w=r or sh.windows[-1];w.resize(1200,740);QTest.qWait(500);return w
def drain():
    while queue:
        w0,m=queue.pop(0)
        for a in m.actions():
            if a.isSeparator() or not a.isEnabled():continue
            if a.menu():queue.append((w0+'>'+a.text(),a.menu()));continue
            k=(w0,a.text())
            if k in seen:continue
            seen.add(k);n=len(bad);where[0]=w0+'>'+a.text()
            try:a.trigger()
            except Exception:oops(*sys.exc_info())
            QTest.qWait(25)
            if len(bad)>n:print('   en',k,flush=True)
            if not sh.windows:new()
end=time.time()+38;w=new();done=set()
for lap in range(3):
    from PyQt6 import sip
    if sip.isdeleted(w):w=sh.windows[-1] if sh.windows else new()
    for name in sorted({(type(b).__name__,b.objectName(),b.text(),b.toolTip()) for b in w.findChildren(QAbstractButton)}):
        QTest.qWait(5)
        if name in done or time.time()>end:continue
        if not sh.windows or w not in sh.windows:w=sh.windows[-1] if sh.windows else new()
        b=next((b for b in w.findChildren(QAbstractButton) if not sip.isdeleted(b) and b.isVisibleTo(w) and (type(b).__name__,b.objectName(),b.text(),b.toolTip())==name and b.isEnabled()),None)
        if b is None or 'Cerrar' in name[3] and lap<2:continue
        done.add(name);n=len(bad);where[0]=name[2] or name[3];b.click() if not sip.isdeleted(b) else None;QTest.qWait(40);drain()
        if len(bad)>n:print('   botón',name,flush=True)
    if w in sh.windows:
        for v in [w]+w.findChildren(QWidget):
            if time.time()<end and not sip.isdeleted(v) and v.isVisible() and v.contextMenuPolicy()!=Qt.ContextMenuPolicy.NoContextMenu:
                from PyQt6.QtGui import QContextMenuEvent
                where[0]='derecho '+type(v).__name__;at=v.rect().center()
                if where[0] in done or 'WebEngine' in where[0] or 'QuickWidget' in where[0]:continue
                done.add(where[0]);QApplication.sendEvent(v,QContextMenuEvent(QContextMenuEvent.Reason.Mouse,at,v.mapToGlobal(at)));drain()
which=='navegador' and print('menú de los puntos',any(k[1]=='Historial' for k in seen),any('Traer' in k[1] for k in seen));print(which,'botones',len(done),'entradas',len(seen),'ERRORES',len(bad),bad,flush=True);os._exit(0)
