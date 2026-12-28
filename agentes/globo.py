import os,subprocess,json,random,math,time
from pathlib import Path
import gi,cairo
gi.require_version('Gtk','3.0')
gi.require_version('GtkLayerShell','0.1')
gi.require_version('PangoCairo','1.0')
from gi.repository import Gdk,Gtk,Gio,GLib,Pango,PangoCairo,GtkLayerShell as Layer
def surface(m,name,width,height,top=False):
    w=Gtk.Window()
    w.set_title(name)
    w.set_visual(w.get_screen().get_rgba_visual())
    w.set_app_paintable(True);w.set_accept_focus(False)
    Layer.init_for_window(w);Layer.set_namespace(w,name)
    # OVERLAY queda por encima de las ventanas de las apps (p. ej. una pestaña de Espacios); TOP, por debajo
    Layer.set_layer(w,Layer.Layer.OVERLAY if top else Layer.Layer.TOP);Layer.set_monitor(w,m)
    Layer.set_keyboard_mode(w,Layer.KeyboardMode.NONE)
    Layer.set_exclusive_zone(w,-1)
    for edge in (Layer.Edge.TOP,Layer.Edge.LEFT):Layer.set_anchor(w,edge,True)
    w.set_size_request(width,height);w.set_resizable(False)
    return w
def move_to(w,x,y):
    Layer.set_margin(w,Layer.Edge.LEFT,round(x));Layer.set_margin(w,Layer.Edge.TOP,round(y))
def clear(w,c):
    c.set_operator(cairo.OPERATOR_SOURCE);c.set_source_rgba(0,0,0,0);c.paint()
    c.set_operator(cairo.OPERATOR_OVER)
    return True
class Comic:
    def __init__(self,m,small):
        self.width=254 if small else 318
        self.height=146 if small else 164
        self.w=surface(m,'nimbo-comic',self.width,self.height)
        self.w.connect('draw',self.draw)
        self.layout=self.w.create_pango_layout('')
        self.layout.set_width((self.width-44)*Pango.SCALE)
        self.layout.set_font_description(Pango.FontDescription('Noto Sans SemiBold '+('10' if small else '11')))
        self.layout.set_wrap(Pango.WrapMode.WORD_CHAR)
        self.layout.set_alignment(Pango.Alignment.CENTER)
        self.key=None
    def show(self,text,g,x,y,s):
        key=(text,round(x),round(y))
        if self.key==key:return
        self.key=key
        if not text:self.w.hide();return
        self.layout.set_text(text,-1)
        self.h=self.layout.get_pixel_size()[1]+24
        self.above=y>self.h+24
        x0=min(max(4,x+s/2-self.width/2),g.width-self.width-4)
        self.tip=min(self.width-35,max(35,x+s/2-x0))
        y0=y-self.height+5 if self.above else y+s-4
        move_to(self.w,x0,max(0,y0))
        self.top=(min(y,self.height)-self.h-18 if self.above else 19)
        if self.above and y>=self.height-5:self.top=self.height-self.h-21
        self.w.show_all();self.w.input_shape_combine_region(cairo.Region())
        self.w.queue_draw()
    def draw(self,w,c):
        clear(w,c)
        if not self.key or not self.key[0]:return True
        x=6;y=self.top;right=self.width-6;bottom=y+self.h;r=17;a=self.tip
        def outline():
            c.move_to(x+r,y)
            if not self.above:c.line_to(a-13,y);c.line_to(a,y-14);c.line_to(a+9,y)
            c.arc(right-r,y+r,r,-math.pi/2,0)
            c.arc(right-r,bottom-r,r,0,math.pi/2)
            if self.above:c.line_to(a+11,bottom);c.line_to(a,bottom+14);c.line_to(a-13,bottom)
            c.arc(x+r,bottom-r,r,math.pi/2,math.pi)
            c.arc(x+r,y+r,r,math.pi,math.pi*1.5);c.close_path()
        c.save();c.translate(0,3);outline();c.set_source_rgba(.12,.21,.45,.2);c.fill();c.restore()
        outline();c.set_source_rgba(.025,.075,.12,.985);c.fill_preserve()
        c.set_source_rgb(.16,.68,.78);c.set_line_width(2);c.stroke()
        c.move_to(22,y+12);c.set_source_rgb(.82,.96,1);PangoCairo.show_layout(c,self.layout)
        return True

def within(g,x,y):
    return g.x<=x<g.x+g.width and g.y<=y<g.y+g.height
def nearest(windows,x,y):
    def distance(w):
        g=w.g
        return max(g.x-x,0,x-g.x-g.width+1)**2+max(g.y-y,0,y-g.y-g.height+1)**2
    return min(windows,key=distance)
def overlap(x,y,width,height,b):
    a,d,w,h,_=b
    return max(0,min(x+width,a+w)-max(x,a))*max(0,min(y+height,d+h)-max(y,d))
def refuge(windows,boxes,s,x,y):
    # Prioridad al monitor libre. Si todos están ocupados, elegir huecos reales.
    choices=[]
    for w in windows:
        g=w.g
        local=[b for b in boxes if overlap(g.x,g.y,g.width,g.height,b)]
        if any(b[4] for b in local):continue
        samples=[(g.x+g.width-s-18,g.y+150),(g.x+18,g.y+150)]
        samples.extend((u,v) for u in range(g.x+10,g.x+g.width-s,36) for v in (g.y+12,g.y+g.height-s-66))
        samples.extend((u,v) for v in range(g.y+18,g.y+g.height-s-55,36) for u in (g.x+10,g.x+g.width-s-10))
        if within(g,x,y) and within(g,x+s-1,y+s-1):samples.insert(0,(x,y))
        for a,b in samples:
            if all(not overlap(a-4,b-4,s+8,s+8,rect) for rect in local):
                choices.append((bool(local),a,b,w));break
    return min(choices,key=lambda q:(q[0],q[1]!=x or q[2]!=y)) if choices else None

class Watch:
    def __init__(self,pet):
        self.pet=pet
        self.bus=Gio.bus_get_sync(Gio.BusType.SESSION)
        self.info=Gio.DBusNodeInfo.new_for_xml('<node><interface name="org.nimbo.Sitio"><method name="Update"><arg type="s" direction="in"/></method></interface></node>')
        self.bus.register_object('/Sitio',self.info.interfaces[0],self.update,None,None)
        self.bus.call_sync('org.freedesktop.DBus','/org/freedesktop/DBus','org.freedesktop.DBus','RequestName',GLib.Variant('(su)',('org.nimbo.Sitio',4)),None,0,1500)
        Gio.bus_watch_name_on_connection(self.bus,'org.kde.KWin',Gio.BusNameWatcherFlags.NONE,self.register,None)
    def register(self,conn,name,owner):
        self.owner=owner
        path=Path(__file__).parent
        subprocess.run([str(path/'register-kwin-script'),'--quitar','nimbo-sitio'],timeout=8,stdout=subprocess.DEVNULL)
        subprocess.Popen([str(path/'register-kwin-script'),'nimbo-sitio',str(path/'sitio.js')])
    def update(self,conn,sender,path,iface,method,args,reply):
        if sender==getattr(self,'owner',None):
            boxes,category,nimbo_open=json.loads(args.unpack()[0])
            if category!=self.pet.activity:
                self.pet.activity=category;self.pet.since=time.monotonic()
                self.pet.joke=''
            if boxes!=self.pet.boxes:
                self.pet.boxes=boxes;self.pet.relocate=time.monotonic()+.28
            if nimbo_open!=self.pet.concealed:
                self.pet.set_concealed(nimbo_open)
        reply.return_value(GLib.Variant('()',()))
