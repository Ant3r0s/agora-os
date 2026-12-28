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
town=H.Town()
def run(s):GLib.timeout_add(int(s*1000),Gtk.main_quit);Gtk.main()
import raton;ra=raton.Raton()
run(4);print('libres',len(town.skins))
def go(n,x=700,y=760,**k):
    town.skins and None;r=town.errand(json.dumps({'id':n,'texto':'Tienes 3 sin leer en trabajo. El último, de Ana Belén Martínez: «Presupuesto de la cocina, segunda versión». ¿Te lo abro?','sitio':[x,y],'segundos':12,**k}))
    for _ in range(40):
        run(.2);s=next((s for s in town.skins.values() if getattr(s.who.scene,'asking',False)),None)
        if s:break
    return r,s
r,s=go('uno');run(1);t=threading.Thread(target=foto.shot,args=('c-pregunta',));t.start();run(1.2)
print(r,'pregunta',bool(s),'zona',s.reach,'segundo a la vez',town.errand(json.dumps({'id':'x','texto':'x','sitio':[9,9]})))
al=s.b.get_window().get_origin();print('origen',al)
b=s.reach;bx=min(max(4,s.who.x-s.g.x-H.BUBBLE/2),s.g.width-H.BUBBLE-4);by=s.who.y-s.g.y-H.SIZE-H.BUBH+40;X,Y=bx+b[0]+b[2]/2,by+b[1]+b[3]/2
ra.go(X,Y-14,lambda ms:run(ms/1000));ra.click();run(1.5);print('clic en el bocadillo',X,Y,sent,'zona',s.reach,'dice',s.who.message)
run(2.5);r,s=go('dos',200);print('zona 2',s.reach);s.town.poke(s);run(.3);print('clic en el cuerpo',sent)
run(2.5);town.boxes=[[20,85,1320,590,False]];r,s=go('arriba',900,85);run(1);t=threading.Thread(target=foto.shot,args=('d-arriba',));t.start();run(1);print('arriba',s.who.y,s.reach,s.under,s.shown[:20]);town.reply(s,'no');town.boxes=[];run(2);r,s=go('tres',1200);run(13);print('sin respuesta',s.reach,s.who.message,s.who.scene,sent);os._exit(0)
