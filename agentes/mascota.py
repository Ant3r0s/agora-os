#!/usr/bin/python
import gi,os,time,socket,math,sys,json,subprocess
from pathlib import Path
gi.require_version('Gtk','3.0')
gi.require_version('GtkLayerShell','0.1')
from gi.repository import Gtk,Gdk,GLib,GtkLayerShell as Layer
import cairo
from labios import ADDRESS
from globo import Comic,Watch,surface,move_to,clear,within,nearest,refuge,overlap
import random
from math import sin,cos,pi
R=Path(os.environ['XDG_RUNTIME_DIR'])
now=time.monotonic
POSFILE=Path.home()/'.local/state/nimbo/posicion.json'
POSFILE.parent.mkdir(parents=True,exist_ok=True)
def clamp(v,a,b):return max(a,min(b,v))
def paint(c,t,walk,mood,look,voice,hover):
    def color(h,alpha=1):c.set_source_rgba(*(int(h[i:i+2],16)/255 for i in (0,2,4)),alpha)
    def oval(x,y,w,h,fill,alpha=1,edge=None):
        c.save();c.translate(x,y);c.scale(w,h);c.arc(0,0,1,0,2*pi);c.restore()
        color(fill,alpha);c.fill_preserve()
        if edge:color(edge);c.set_line_width(1.7);c.stroke()
        else:c.new_path()
    def line(x,y,a,b,w,col):
        color(col);c.set_line_width(w);c.move_to(x,y);c.line_to(a,b);c.stroke()
    def box(x,y,w,h,r,colors,edge):
        for i,(a,b) in enumerate([(x+w-r,y+r),(x+w-r,y+h-r),(x+r,y+h-r),(x+r,y+r)]):
            c.arc(a,b,r,(i-1)*pi/2,i*pi/2)
        c.close_path()
        g=cairo.LinearGradient(x,y,x,y+h)
        for i,col in enumerate(colors):g.add_color_stop_rgb(i/(len(colors)-1),*(int(col[k:k+2],16)/255 for k in (0,2,4)))
        c.set_source(g);c.fill_preserve();color(edge);c.set_line_width(1.8);c.stroke()
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    worried=mood in ('error','wait')
    active=mood in ('work','listen','eye')
    accent='ffb961' if worried else 'c5adff' if active else '50f1e4'
    shell=['1e4c66','102c48','061728']
    oval(60,113,35,5,'19316c',.19)
    step=sin(t*12) if walk else 0
    for side in (-1,1):
        x=60+side*13
        y=105-max(0,side*step)*7
        line(x,87,x+side*step*9,y,8,'4865ac')
        box(x+side*step*9-10,y-5,20,11,5,shell,'5671bd')
    c.translate(0,abs(step)*-3 if walk else 1.8*sin(t*2))
    box(37,60,46,36,16,shell,'637fc7')
    oval(60,86,6,5,'475d9e');oval(60,85,3,2.7,accent)
    for side in (-1,1):
        wave=hover or mood=='done'
        x=60+side*(42+(4*sin(t*8) if wave else -3))
        y=(51+6*sin(9*t)) if wave and side==1 else 80+side*step*8+(5*sin(t*6+side) if active else 0)
        line(60+side*19,79,x,y,8,'6581c8')
        oval(x,y,10,10,'42b9ce',1,'6988cf')
        oval(x-side*7,y-3,4,5,'c5dcff')
    line(60,27,60,11,4,'5e7cc8')
    oval(60,10,9+sin(t*4),9+sin(t*4),accent,.22)
    oval(60,10,5.8,5.8,accent,1,'4c70bd')
    oval(58,8,2,2,'ffffff')
    box(16,19,88,60,28,shell,'6586ce')
    box(23,26,74,46,21,['182b53','223358','314277'],'829be3')
    blink=t%4.7<.15
    for s in (-1,1):
        x=60+s*15+look*4
        if blink:line(x-6,45,x+6,45,3,accent)
        elif mood=='done':
            color(accent);c.set_line_width(4);c.arc(x,48,6,pi,2*pi);c.stroke()
        else:
            oval(x,44,8 if mood=='eye' else 7,7 if worried else 10,accent)
            oval(x-2,40,2.7,2.7,'ffffff')
        oval(60+s*24,55,4,1.8,'ffabd7',.75)
    if voice>.025 or mood=='listen':
        oval(60,61,4+voice*4,2+voice*4.8,accent)
        if voice>.38:oval(60,62,4,voice*2.7,'263364')
    else:
        color(accent);c.set_line_width(2.8);c.move_to(54,63 if worried else 59);c.curve_to(57,57 if worried else 65,63,57 if worried else 65,66,63 if worried else 59);c.stroke()

ITEMS=[('Chat','taller-voz','mail-message-new'),('Hablar','taller-hablar','audio-input-microphone'),('Pantalla','nimbo-piloto','video-display'),('Órbita','taller-rueda','view-grid'),('Actividad','taller-agentes','utilities-system-monitor'),('Guía','taller-cuaderno','help-contents'),('Más',None,'applications-utilities'),('Silencio · parar voz','nimbo-stop','media-playback-stop')]
class Pet:
    def __init__(self):
        self.display=Gdk.Display.get_default()
        self.windows=[];self.menu=None;self.drag=None;self.hover=False
        self.energy=0;self.mouth=0;self.audio=0;self.mood='idle';self.last=None;self.event=0
        self.channel=socket.socket(socket.AF_UNIX,socket.SOCK_DGRAM)
        self.channel.setblocking(False)
        Path(ADDRESS).unlink(missing_ok=True)
        self.channel.bind(ADDRESS)
        GLib.io_add_watch(self.channel,GLib.IO_IN,self.hear)
        self.display.connect('monitor-added',self.later)
        self.display.connect('monitor-removed',self.later)
        self.pending=0;self.prev=now();self.laststate=0
        self.boxes=[];self.caption='';self.hidden=False;self.stay=False;self.concealed=False;self.nextpos=0
        self.joke='';self.nextjoke=now()+random.uniform(360,720);self.until=0
        self.manual=0;self.relocate=0;self.silence=False
        self.build()
        self.activity='silencio';self.since=now();self.reflect=None;self.previous=''
        self.watcher=Watch(self)
        GLib.timeout_add(40,self.tick)
    def hear(self,*_):
        try:
            while True:
                data=self.channel.recv(1024)
                if data:self.caption=data[1:].decode(errors='ignore');self.energy=data[0]/255;self.audio=now()
        except BlockingIOError:pass
        return True
    def later(self,*_):
        if self.pending:GLib.source_remove(self.pending)
        self.pending=GLib.timeout_add(650,self.build)
    def build(self):
        self.pending=0
        if self.menu:self.menu.popdown()
        for w in self.windows:
            w.hit.destroy();w.comic.w.destroy();w.destroy()
        self.windows=[];self.hover=False;self.drag=None
        monitors=[self.display.get_monitor(i) for i in range(self.display.get_n_monitors())]
        if not monitors:return False
        monitors.sort(key=lambda m:m.get_geometry().x)
        self.dual=len(monitors)>1
        self.size=82 if self.dual else 58
        self.s=self.size
        for m in monitors:
            w=surface(m,'nimbo-avatar',self.s,self.s)
            w.g=m.get_geometry();w.tx=w.ty=0
            w.connect('draw',self.draw)
            w.hit=surface(m,'nimbo-gesto',self.s,self.s)
            w.hit.g=w.g;w.hit.tx=w.hit.ty=0
            w.hit.connect('draw',clear)
            w.comic=Comic(m,not self.dual)
            w.hit.add_events(Gdk.EventMask.BUTTON_PRESS_MASK|Gdk.EventMask.BUTTON_RELEASE_MASK|Gdk.EventMask.POINTER_MOTION_MASK|Gdk.EventMask.ENTER_NOTIFY_MASK|Gdk.EventMask.LEAVE_NOTIFY_MASK)
            w.hit.connect('enter-notify-event',self.enter)
            w.hit.connect('leave-notify-event',self.leave)
            w.hit.connect('button-press-event',self.press)
            w.hit.connect('motion-notify-event',self.move)
            w.hit.connect('button-release-event',self.release)
            self.windows.append(w)
        a,b=self.windows[0].g,self.windows[-1].g
        self.x=b.x+b.width-self.s-22;self.y=b.y+154
        joint=min(a.y+a.height,b.y+b.height)-self.s-98
        right=self.x;left=a.x+26
        self.route=[(right,joint),(left,joint),(left,a.y+60),(left,joint),(right,joint),(right,b.y+154)]
        self.freepath=self.route
        self.index=0;self.walk=False;self.look=0;self.pause=now()+18
        self.relocate=now()+.4;self.manual=0;self.hidden=False;self.stay=False
        self.place()
        print('Perfil',[(w.g.x,w.g.y,w.g.width,w.g.height) for w in self.windows],self.size,flush=True)
        return False
    def set_concealed(self,hidden):
        self.concealed=hidden
        if self.menu:self.menu.popdown()
        self.place()
    def place(self):
        for w in self.windows:
            g=w.g;s=self.s;x=round(self.x)-g.x;y=round(self.y)-g.y
            if self.concealed or x<=-s or x>=g.width or y<=-s or y>=g.height:
                w.hide()
                if not self.drag:w.hit.hide()
                w.comic.w.hide()
                continue
            u=clamp(x,0,g.width-s);v=clamp(y,0,g.height-s)
            w.tx=x-u;w.ty=y-v
            move_to(w,u,v)
            if not w.get_visible():
                w.show_all();w.input_shape_combine_region(cairo.Region())
            if not self.drag:
                h=w.hit;h.tx=w.tx;h.ty=w.ty
                move_to(h,u,v)
                if self.hidden:h.hide()
                else:
                    if not h.get_visible():h.show_all()
                    h.input_shape_combine_region(cairo.Region(cairo.RectangleInt(w.tx+int(.06*s),w.ty,int(.88*s),s)))
            w.queue_draw()

    def layer(self,behind):
        if behind==self.hidden:return
        self.hidden=behind
        for w in self.windows:Layer.set_layer(w,Layer.Layer.BOTTOM if behind else Layer.Layer.TOP)
        self.place()

    def avoid(self,t):
        self.relocate=0
        self.stay=False;self.silence=False
        if not self.boxes:
            self.route=self.freepath;self.index=0;self.layer(False);return
        dest=refuge(self.windows,self.boxes,self.s,self.x,self.y)
        if dest:
            busy,x,y,w=dest
            self.stay=busy
            self.layer(False)
            if (self.x,self.y)!=(x,y):
                self.x=x;self.y=y;self.place();self.pause=t+10
            if not busy:
                g=w.g
                l=g.x+26;r=g.x+g.width-self.s-26;top=g.y+150;low=g.y+g.height-self.s-95
                self.route=[(r,low),(l,low),(l,top),(r,top)];self.index=0
            else:self.route=self.freepath
        else:
            self.stay=True
            safe=[w.g for w in self.windows if not any(b[4] and overlap(w.g.x,w.g.y,w.g.width,w.g.height,b) for b in self.boxes)]
            self.silence=not safe
            if safe:
                g=safe[-1];self.x=g.x+g.width-self.s-16;self.y=g.y+g.height-self.s-88
            self.layer(not self.caption or self.silence)
            self.place()
    def wonder(self,t):
        if not hasattr(self,'reflect'):return
        quiet=(Path.home()/'.config/nimbo-silencio').exists() if self.reflect or t>=self.nextjoke else False
        allowed=(not quiet and self.activity not in ('silencio','vídeo') and not self.menu and not self.drag and
                 not self.caption and self.mood=='idle' and not any(b[4] for b in self.boxes) and t-self.audio>45)
        if self.reflect:
            p=self.reflect
            if p.poll() is None:
                if not allowed or self.snapshot!=self.activity or t-self.started>66:
                    if not self.cancelled:p.terminate()
                    self.cancelled=True
                return
            self.reflect=None
            line=p.stdout.read(500).strip()
            if allowed and p.returncode==0 and not self.cancelled and self.activity==self.snapshot and line:
                self.joke=self.previous=line;self.until=t+max(4,len(line)/12)
            return
        if t<self.nextjoke:return
        self.nextjoke=t+45
        if not allowed or t-self.since<45 or os.getloadavg()[0]>3.2:return
        if subprocess.run(['pgrep','-x','llama-server'],stdout=subprocess.DEVNULL).returncode==0:return
        self.snapshot=self.activity;self.started=t;self.cancelled=False
        self.nextjoke=t+random.uniform(720,1450)
        self.reflect=subprocess.Popen([sys.executable,str(Path(__file__).with_name('ocurrencia.py'))],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
        self.reflect.stdin.write(json.dumps([self.activity,min(90,int((t-self.since)/60)),len(self.boxes),len(self.windows),self.previous])+'\n')
        self.reflect.stdin.close()

    def balloon(self,t):
        if t-self.audio>.25:self.caption=''
        if self.caption:self.joke=''
        if t>self.until:self.joke=''
        self.wonder(t)
        text=self.caption or self.joke
        try:
            session=json.loads((R/'nimbo-sesion').read_text())
            if session.get('busy') and time.time()-session.get('at',0)<2:
                self.mood=session.get('mode','work')
                text=self.caption or session.get('label','')[:63]
        except (OSError,ValueError):pass
        try:
            if time.time()-json.loads((R/'nimbo-invocado.json').read_text())['at']<3.8:
                text='Te escucho…';self.mood='listen'
        except (OSError,ValueError,KeyError):pass
        if self.drag or self.menu or self.silence:text=''
        owner=nearest(self.windows,self.x+self.s/2,self.y+self.s/2)
        for w in self.windows:
            w.comic.show(text if w is owner else '',w.g,self.x-w.g.x,self.y-w.g.y,self.s)

    def draw(self,w,c):
        c.set_operator(cairo.OPERATOR_SOURCE);c.set_source_rgba(0,0,0,0);c.paint()
        c.set_operator(cairo.OPERATOR_OVER);c.translate(w.tx,w.ty);c.scale(self.s/120,self.s/120)
        paint(c,now(),self.walk,self.mood,self.look,self.mouth,self.hover)
        return True
    def enter(self,w,e):
        self.hover=True;self.walk=False
    def leave(self,w,e):
        if not self.drag:self.hover=False;self.pause=max(self.pause,now()+3)
    def press(self,w,e):
        if e.button==1:self.drag=(self.x,self.y,e.x,e.y,False)
        elif e.button in (2,3):self.run(4 if e.button==2 else 1)
    def move(self,w,e):
        self.look=clamp((e.x-w.tx)/self.s*2-1,-1,1)
        if not self.drag:return
        x,y,a,b,m=self.drag
        dx=e.x-a;dy=e.y-b
        if not m and abs(dx)+abs(dy)<6:return
        self.drag=(x,y,a,b,True)
        px=x+dx;py=y+dy
        g=nearest(self.windows,px+self.s/2,py+self.s/2).g
        self.y=clamp(py,g.y,g.y+g.height-self.s)
        lo,hi=g.x,g.x+g.width
        for other in self.windows:
            f=other.g
            if f.y<=self.y and self.y+self.s<=f.y+f.height:
                if f.x+f.width==lo:lo=f.x
                if f.x==hi:hi=f.x+f.width
        self.x=clamp(px,lo,hi-self.s)
        self.place()
    def release(self,w,e):
        if not self.drag:return
        moved=self.drag[-1];self.drag=None
        if moved:
            g=nearest(self.windows,self.x+self.s/2,self.y+self.s/2).g
            self.x=clamp(self.x,g.x,g.x+g.width-self.s);self.y=clamp(self.y,g.y,g.y+g.height-self.s)
            self.pause=now()+75;self.manual=now()+12;self.relocate=self.manual
            self.hover=False;self.place();return
        menu=Gtk.Menu();self.menu=menu
        menu.get_style_context().add_class('nimbo')
        for i,(label,_,icon) in enumerate(ITEMS):
            item=Gtk.MenuItem();row=Gtk.Box(spacing=12)
            row.pack_start(Gtk.Image.new_from_icon_name(icon,Gtk.IconSize.MENU),False,False,0)
            row.pack_start(Gtk.Label(label=label,xalign=0),True,True,0)
            item.add(row);item.connect('activate',lambda _,k=i:self.run(k));menu.append(item)
        menu.connect('deactivate',self.closed)
        menu.show_all()
        menu.popup_at_widget(w,Gdk.Gravity.SOUTH_EAST,Gdk.Gravity.NORTH_EAST,e)
    def closed(self,*_):
        self.menu=None;self.hover=False;self.pause=now()+15
    def run(self,i):
        key=ITEMS[i][1]
        if i==0:
            subprocess.Popen(['qdbus6','org.nimbo.Centro','/Centro','org.nimbo.Centro.Open','chat'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            return
        if i==1 or key=='nimbo-stop':
            command=[sys.executable,str(Path(__file__).with_name('voz_mascota.py')),'--parar' if key=='nimbo-stop' else '--invocar']
            subprocess.Popen(command,start_new_session=True)
            return
        subprocess.Popen(['gtk-launch',key+'.desktop'] if key else [sys.executable,str(Path(__file__).with_name('cuaderno.py')),'--herramientas'],start_new_session=True)
    def state(self,t):
        self.laststate=t
        for file in ('nimbo-ojo','nimbo-voz','taller-agentes-status.json'):
            try:
                d=json.loads((R/file).read_text())
                if 'mode' in d:
                    if time.time()*1000-d['time']<4600 and d['mode']!='idle':self.mood=d['mode'];return
                    continue
                m=d.get('_mascota',{}).get('state')
                if self.last!=d['_last']:
                    if self.last is not None:self.event=t
                    self.last=d['_last']
                busy=any(d.get(k['key']) for k in d['_agents'])
                self.mood=('wait' if m=='waiting' else 'work') if busy else ('error' if m=='error' else 'done') if t-self.event<4 else 'idle'
            except (OSError,ValueError,KeyError):continue
    def write_position(self,t):
        if self.concealed or t<self.nextpos:return
        self.nextpos=t+.3
        try:
            data=json.dumps({'x':round(self.x+self.s/2),'y':round(self.y+self.s/2),'t':time.time()})
            tmp=POSFILE.with_suffix('.tmp');tmp.write_text(data);tmp.replace(POSFILE)
        except OSError:pass
    def tick(self):
        if not self.windows:return True
        t=now();dt=min(.09,t-self.prev);self.prev=t
        self.write_position(t)
        if t-self.laststate>.7:self.state(t)
        if t-self.audio>.13:self.energy=0
        if not self.pending and not self.menu and not self.drag and t>=self.manual:
            if (self.relocate and t>=self.relocate) or (self.stay and bool(self.caption)!=getattr(self,'wasSpeaking',False)):
                self.avoid(t)
        self.wasSpeaking=bool(self.caption)
        self.balloon(t)
        self.mouth=.22*self.mouth+.78*self.energy
        self.walk=not(self.stay or self.joke or self.pending or self.hover or self.menu or self.drag or t<self.pause or self.mood in ('eye','listen','wait') or t-self.audio<.25)
        if self.walk:
            x,y=self.route[self.index];dx=x-self.x;dy=y-self.y;d=math.hypot(dx,dy)
            self.look=clamp(dx/20,-1,1)
            if d<5:self.index=(self.index+1)%len(self.route);self.pause=t+14;self.walk=False
            else:
                speed=min(70*dt,d);self.x+=dx*speed/d;self.y+=dy*speed/d;self.place()
        elif self.hover or self.mouth>.01 or int(t*10)!=int((t-dt)*10):
            for w in self.windows:
                if w.get_visible():w.queue_draw()
        return True

if __name__=='__main__':
    if not Layer.is_supported():sys.exit('Necesito Wayland con soporte de capas.')
    css=Gtk.CssProvider()
    css.load_from_data(b'menu.nimbo {background:#f5faff;border:1px solid #b1c8e8;border-radius:16px;padding:7px;}menu.nimbo menuitem {color:#22395d;border-radius:9px;padding:9px 18px;font: bold 13px "Noto Sans";}menu.nimbo menuitem:hover {background:#d6e8ff;color:#203879;}')
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    pet=Pet();Gtk.main()
