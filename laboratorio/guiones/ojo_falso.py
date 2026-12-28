"""La mini cámara sin cámara: una imagen pintada, y su sitio en un archivo para poder medirlo."""
import os,sys,json
H=os.path.expanduser;sys.path[:0]=[H('~/.local/share/nimbo-centro'),H('~/.local/share/taller')]
import cairo,ojo as O
from gi.repository import GLib,Gtk
def fake(self):
    s=cairo.ImageSurface(cairo.FORMAT_RGB24,480,270);c=cairo.Context(s)
    for k,col in enumerate(((.15,.45,.6),(.2,.6,.55),(.9,.6,.3),(.5,.35,.7))):c.set_source_rgb(*col);c.rectangle(k*120,0,120,270);c.fill()
    c.set_source_rgb(.95,.85,.75);c.arc(240,120,60,0,6.3);c.fill();c.rectangle(170,190,140,90);c.fill();self.image=s;self.trouble='';self.resize();return False
O.Ojo.open=fake
if os.environ.get('VER'):
    for name in ('press','click','drop','motion','settle'):
        def wrap(real,name):
            def run(self,*a):print(name,[(round(e.x),round(e.y)) for e in a[1:] if hasattr(e,'x')],self.over,bool(self.held),self.drag,getattr(self,'cam',0),(self.w.get_allocated_width(),self.w.get_allocated_height()),flush=True);return real(self,*a)
            return run
        setattr(O.Ojo,name,wrap(getattr(O.Ojo,name),name))
o=O.Ojo();o.born=-99
def say():
    g=o.monitor.get_geometry();b=o.box
    open('/tmp/ojo.json.t','w').write(json.dumps({'caja':[g.x+b[0],g.y+b[1],b[2],b[3]],'unida':bool(o.dock),'alto':o.high,'sitio':o.spot}));os.replace('/tmp/ojo.json.t','/tmp/ojo.json');return True
GLib.timeout_add(100,say);Gtk.main()
