import os,sys,time,subprocess,traceback,functools;print=functools.partial(print,flush=True)
from pathlib import Path
B=Path.home()/'.local/share/nimbo-centro';sys.path[:0]=['/tmp/caja',str(B),str(Path.home()/'.local/share/taller')]
os.environ['GDK_BACKEND']='wayland'
c=Path.home()/'.config/Ágora';c.mkdir(parents=True,exist_ok=True);(c/'Apariencia.conf').write_text('[General]\nhora_vidrio='+(os.environ['HORA'] or 'noche')+'\n')
(Path.home()/'.config/nimbo/gota.json').unlink(missing_ok=True)
import gota
from gi.repository import GLib,Gtk
import foto
def shot(n):foto.draw(n,G.w,G.paint)
ed=subprocess.Popen(['python3','-c','''
import sys
from PyQt6.QtWidgets import QApplication,QTextEdit
a=QApplication(["ed"]);a.setDesktopFileName("org.kde.kate");e=QTextEdit("<h2>Carta al casero</h2><p>Buenos dias, le escribo por que la caldera a vuelto a fallar.</p>");e.setWindowTitle("Carta");e.resize(1200,640);e.show();a.exec()'''])
G=gota.Gota()
real=G.child
def fake(what,text):
    code='import sys,time\nfor w in %r.split(" "):\n sys.stdout.write(w+" ");sys.stdout.flush();time.sleep(.02)'%({'corregir':'Buenos días, le escribo porque la caldera ha vuelto a fallar.','resumir':' '.join(['La caldera falla y pide que la revisen.']*14)}.get(what,'Good morning'))
    if what=='explicar':code='import sys;sys.stderr.write("IA en la nube desactivado en Centro");sys.exit(3)'
    return subprocess.Popen(['python3','-c',code],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
G.child=fake
def sel(t):subprocess.run(['wl-copy','--primary'],input=t.encode(),timeout=5)
def wait(s):
    end=time.monotonic()+s
    while time.monotonic()<end:
        while Gtk.events_pending():Gtk.main_iteration()
        time.sleep(.01)
try:
    wait(2.5);sel('Buenos dias, le escribo por que la caldera a vuelto a fallar.');wait(1.6);print('estado',G.state,G.window);shot('1-gota')
    G.hot=True;G.open('panel');wait(.7);shot('2-panel')
    G.do('corregir');wait(1.6);shot('3-corregir');print('respuesta',G.answer)
    G.do('volver');G.do('resumir');wait(4);shot('4-resumir');G.do('volver');G.do('explicar');wait(.7);shot('5-error')
    G.shut();sel('1.250,40 + 21%');wait(1.4);print(G.state,G.smart);G.open('panel');wait(.6);shot('6-cuenta')
    G.shut();sel('#ff8f6b');wait(1.4);G.open('panel');wait(.6);shot('7-color');G.copy('hola');print('copiado',subprocess.run(['wl-paste','-n'],capture_output=True,text=True,timeout=4).stdout)
    G.shut();sel('una clave 4111 1111 1111 1111');wait(1.4);print('clave: ',repr(G.state))
    sel('otra cosa');wait(1.2);print('sale',G.state);wait(5.5);print('se va',repr(G.state))
    print('nota',G.note('Llamar al casero mañana'))
    import resource;print('MB',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss//1000)
    t=time.process_time();wait(4);print('CPU en reposo %.3f s en 4'%(time.process_time()-t))
except Exception:traceback.print_exc()
ed.kill();G.ear.kill();os._exit(0)
