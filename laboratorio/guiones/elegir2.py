import base,subprocess,os,sys,threading
from pathlib import Path
from PyQt6.QtTest import QTest
B=Path.home()/'.local/share/nimbo-centro';kids=[]
PADRE='''
import gi,sys
gi.require_version("Gtk","4.0");gi.require_version("GdkWayland","4.0")
from gi.repository import Gtk,GdkWayland,GLib,Gio
def on(app):
    w=Gtk.ApplicationWindow(application=app,title="Programa que pregunta",default_width=600,default_height=400);w.present()
    def ask():
        def got(_t,h):
            print("asa",h[:8],flush=True);b=Gio.bus_get_sync(Gio.BusType.SESSION)
            b.call("org.freedesktop.impl.portal.desktop.nimbo","/org/freedesktop/portal/desktop","org.freedesktop.impl.portal.FileChooser","SaveFile",GLib.Variant("(osssa{sv})",("/a/b","x","wayland:"+h if sys.argv[1]=="si" else "","Guardar el informe",{"current_name":GLib.Variant("s","informe.pdf")})),None,0,20000,None,None)
        w.get_surface().export_handle(got)
    GLib.timeout_add(1500,ask)
a=Gtk.Application(application_id="org.prueba.Padre");a.connect("activate",on);a.run([])
'''
def run(*a):kids.append(subprocess.Popen(a))
def look(h):
    from bridge import run as js
    import threading;box=[];t=threading.Thread(target=lambda:box.append(js("return workspace.windowList().filter(w=>w.normalWindow||w.dialog).map(w=>[String(w.caption),w.dialog,w.transient,w.keepAbove,w.active,w.stackingOrder,w.minimized,Math.round(w.frameGeometry.x),Math.round(w.frameGeometry.y),Math.round(w.frameGeometry.width)]);")));t.start()
    while t.is_alive():QTest.qWait(20)
    out=box[0] if box else [];print(*[r for r in (out or []) if 1],sep='\n  ',flush=True)
def cam(n):
    def f(h):
        sys.path.insert(0,'/tmp/caja');import foto
        t=threading.Thread(target=foto.shot,args=(n,));t.start()
        while t.is_alive():QTest.qWait(30)
    return f
base.go([('',lambda h:(run('/usr/bin/python',str(B/'elegir.py')),QTest.qWait(2500)) and None),('',lambda h:(run('/usr/bin/python','-c',PADRE,'si' if os.environ.get('P') else 'no'),QTest.qWait(5500)) and None),('',look),('',cam('elegir')),('',lambda h:[k.kill() for k in kids] and None)],200)
