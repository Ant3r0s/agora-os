import os,sys,time,json
os.environ['GDK_BACKEND']='wayland';sys.path[:0]=['/tmp/caja',os.path.expanduser('~/.local/share/taller'),os.path.expanduser('~/.local/share/nimbo-centro')]
import habitantes as H,traceback,threading,foto
from gi.repository import Gtk,GLib
sys.excepthook=lambda *a:(print('ERROR'),traceback.print_exception(*a),sys.stdout.flush())
sent=[];real=H.subprocess.Popen
class P(real):
    def __init__(s,a,*k,**w):
        if isinstance(a,list) and a[0]=='qdbus6' and a[-3].endswith('.Ayuda'):sent.append(a[-2:]);a=['true']
        super().__init__(a,*k,**w)
H.subprocess.Popen=P
town=H.Town();print([ (m.get_geometry().x,m.get_geometry().width) for m in town.monitors()])
def run(s):GLib.timeout_add(int(s*1000),Gtk.main_quit);Gtk.main()
import raton;ra=raton.Raton()
run(4);print('libres',len(town.skins))
def go(n,x=700,y=760,**k):
    town.skins and None;r=town.errand(json.dumps({'id':n,'texto':'Tienes 3 sin leer en trabajo. El último, de Ana Belén Martínez: «Presupuesto de la cocina, segunda versión». ¿Te lo abro?','sitio':[x,y],'segundos':12,**k}))
    for _ in range(40):
        run(.2);s=next((s for s in town.skins.values() if getattr(s.who.scene,'asking',False)),None)
        if s:break
    return r,s
r,s=go('uno',2000,760);run(1);t=threading.Thread(target=foto.shot,args=('c-pregunta',));t.start();run(1.2)
print(r,'pregunta',bool(s),'zona',s.reach,'segundo a la vez',town.errand(json.dumps({'id':'x','texto':'x','sitio':[9,9]})))
print('está en',s.who.area,s.who.x,s.who.y);town.reply(s,'nunca');run(.4);print(sent);os._exit(0)
