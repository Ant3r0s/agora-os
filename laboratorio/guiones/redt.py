import sys;sys.path.insert(0,'/tmp/caja')
import base,os,gi,time,runpy
from pathlib import Path
gi.require_version('Gtk','3.0');gi.require_version('Vte','2.91')
from gi.repository import Gtk,GLib,Gio
sys.path[:0]=[str(Path.home()/'.local/share/nimbo-centro'),str(Path.home()/'.local/share/taller')]
import terminal as T
T.Programa.__init__=(lambda f:lambda s:(f(s),s.set_flags(Gio.ApplicationFlags.HANDLES_COMMAND_LINE|Gio.ApplicationFlags.NON_UNIQUE))[0])(T.Programa.__init__)
w=Path.home()/'redprueba';import shutil;shutil.rmtree(w,ignore_errors=True);(w/'d').mkdir(parents=True);(w/'a.txt').write_text('uno');(w/'d/b').write_text('dos')
app=T.Programa();W=[]
def bar():return [x.get_text() if isinstance(x,Gtk.Label) else x.get_label() for x in W[0].bar.get_children()] if W[0].shelf.get_reveal_child() else []
def press(name):
    b=next((x for x in W[0].bar.get_children() if isinstance(x,Gtk.Button) and x.get_label()==name),None);print('botón',name,bool(b));b and b.clicked()
def typ(t):W[0].panel.vte.feed_child((t+'\n').encode())
steps=[(2500,lambda:W.append(app.open_window(str(w)))),(3500,lambda:typ("alias borra='rm -rf'")),(500,lambda:typ("borra a.txt d")),(1800,lambda:print('tras borrar',sorted(p.name for p in w.iterdir()),bar(),flush=True)),(100,lambda:press('Devolver')),(1200,lambda:print('devuelto',sorted(str(p.relative_to(w)) for p in w.rglob('*')),bar(),flush=True)),
(100,lambda:typ('echo nuevo > a.txt')),(1500,lambda:print('pisado',(w/'a.txt').read_text(),bar(),flush=True)),(100,lambda:press('Devolver')),(1000,lambda:print((w/'a.txt').read_text(),flush=True)),
(100,lambda:typ('mv a.txt c.txt')),(1500,lambda:print('mover, callado',bar(),flush=True)),(100,lambda:typ('sudo -n rm nada; rm /etc/nada 2>/dev/null')),(1800,lambda:print(W[0].panel.vte.get_text_range_format(T.Vte.Format.TEXT,0,0,40,120)[0][-700:],bar(),flush=True)),
(100,lambda:typ("t=$EPOCHREALTIME; echo $AGORA_RED fin")),(800,lambda:print(json(W[0].state()),flush=True)),(100,lambda:os._exit(0))]
import json as J;json=J.dumps
def go(k=0):
    if k<len(steps):
        def f():
            try:steps[k][1]()
            except Exception as e:print('ERROR',repr(e),flush=True)
            go(k+1);return False
        GLib.timeout_add(steps[k][0],f)
app.connect('activate',lambda *_:None);app.connect('startup',lambda *_:go());app.hold();app.run(['x'])
