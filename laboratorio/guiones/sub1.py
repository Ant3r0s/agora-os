import os,sys,time,threading,array,wave
os.environ['GDK_BACKEND']='wayland';sys.path[:0]=['/tmp/caja',os.path.expanduser('~/.local/share/nimbo-centro'),os.path.expanduser('~/.local/share/taller')]
import foto,subprocess,subtitulos as S
from gi.repository import Gtk,GLib,Gio
code='''
from PyQt6.QtWidgets import *;from PyQt6.QtCore import *;import sys
a=QApplication(['x']);w=QLabel('vídeo a pantalla completa');w.setStyleSheet('background:#8aa;color:#fff;font-size:40px');w.setAlignment(Qt.AlignmentFlag.AlignCenter);w.showFullScreen();a.exec()'''
v=subprocess.Popen(['python3','-c',code]);time.sleep(2)
lines=iter([(1,'Buenas tardes y bienvenidos al programa.'),(1.5,'Hoy vamos a hablar de cómo se construyó el acueducto de Segovia hace casi dos mil años, y de quienes lo levantaron.'),(1.5,'Sus arcos se sostienen sin una gota de cemento.')])
S.motor.listen=lambda alive:(time.sleep(t) or x for t,x in lines)
S.motor.Oreja=type('O',(),{'write':lambda s,x:x})
bus=Gio.bus_get_sync(Gio.BusType.SESSION);s=S.Subtitulos(bus);Gio.bus_own_name_on_connection(bus,S.NAME,0,None,None)
def run(t):GLib.timeout_add(int(t*1000),Gtk.main_quit);Gtk.main()
def shot(n):t=threading.Thread(target=foto.shot,args=(n,));t.start();run(.9)
run(.7);shot('1');run(1.6);shot('2');run(1.2);shot('3');run(10);shot('4-vacio');print('filas',s.rows,s.shown)
p=subprocess.Popen([sys.executable,os.path.expanduser('~/.local/share/nimbo-centro/subtitulos.py')]);Gtk.main();print('se cierra con la segunda orden',s.on,p.wait(5));v.kill();os._exit(0)
