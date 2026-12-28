import os,subprocess,sys,time
sys.path[:0]=['/tmp/caja',os.path.expanduser('~/.local/share/nimbo-centro'),os.path.expanduser('~/.local/share/taller')]
from bridge import run;from espacios import native_info;import raton
gtk='''
import gi;gi.require_version('Gtk','3.0');from gi.repository import Gtk,GLib,Gdk
w=Gtk.Window(title='gtk');w.set_default_size(400,300);b=Gtk.MenuButton(label='menu');m=Gtk.Menu()
for k in range(6):
    i=Gtk.MenuItem(label='opcion %d'%k);i.show();m.append(i)
b.set_popup(m);b.set_tooltip_text('pista');w.add(b);w.show_all();Gtk.main()'''
qt='''
from PyQt6.QtWidgets import *;from PyQt6.QtCore import *
a=QApplication(['x']);a.setDesktopFileName('org.prueba.Qt');b=QPushButton('menu');m=QMenu();[m.addAction('opcion %d'%k) for k in range(6)];b.setMenu(m);b.setWindowTitle('qt');b.resize(400,300);b.show();a.exec()'''
for _ in range(40):
    if subprocess.run(['busctl','--user','status','org.kde.KWin'],capture_output=True).returncode==0:break
    time.sleep(.25)
time.sleep(1);R=raton.Raton()
J="return workspace.windowList().map(w=>[String(w.caption),String(w.desktopFileName),String(w.resourceClass),'normal',w.normalWindow,'popup',w.popupWindow,'skip',w.skipTaskbar,w.skipPager,w.skipSwitcher,'managed',w.managed,w.transient]);"
for n,c in (('gtk',gtk),('qt',qt)):
    p=subprocess.Popen(['python3','-c',c]);time.sleep(2.5)
    run("const w=workspace.windowList().find(w=>String(w.caption)==='%s');w.frameGeometry={x:200,y:150,width:400,height:300};return 1;"%n);time.sleep(.5)
    R.go(400,320);R.click();time.sleep(1)
    print(n,'TODAS',*run(J),sep='\n   ');print(n,'APPS',[(r['app'],r.get('klass'),r.get('title')) for r in native_info()],flush=True);p.kill();time.sleep(.6)
