import os
src=open('/tmp/caja/isla3.py').read();a=src.index("isla=I.Isla()")
exec(src[:a]+"""
back.hide()
import foto,threading,json
OTRA=Gtk.Window();OTRA.set_title('trabajo');OTRA.set_default_size(700,420);OTRA.show_all()
isla=I.Isla();P=isla.panel;bad=[]
def wait(ms):
    GLib.timeout_add(int(ms),Gtk.main_quit);Gtk.main()
def shot(n):
    for o in ('Virtual-0','Virtual-1'):
        t=threading.Thread(target=foto.shot,args=(n+'-'+o,o));t.start()
        while t.is_alive():wait(30)
def est(t):
    print(f'{t:34} película={bool(isla.cine.film)} {isla.cine.state:7} velos={ {k:round(v.now,2) for k,v in isla.cine.veils.items()} } isla full={isla.full} visible={isla.w.get_visible()} hits={[h[4] for h in isla.hits]} latido={isla.beat}',flush=True)
wait(2500);R=Raton();est('nada');shot('0-puntito')
def peli(app,how,scr='1'):return subprocess.Popen(['python3','/tmp/caja/pelicula.py',scr,app,how],stdin=subprocess.PIPE,text=True)
def di(p,t):p.stdin.write(t+chr(10));p.stdin.flush()
p=peli('google-chrome','mpris');wait(300);T=time.monotonic()
while not isla.cine.veils and time.monotonic()-T<6:wait(30)
wait(330);foto.shot('1-apagando-Virtual-0','Virtual-0') if False else None;v=next(iter(isla.cine.veils.values()));import cairo;q=cairo.ImageSurface(cairo.FORMAT_ARGB32,1920,1080);cc=cairo.Context(q);cc.set_source_rgb(.75,.8,.85);cc.paint();z=cairo.ImageSurface(cairo.FORMAT_ARGB32,1920,1080);v.draw(None,cairo.Context(z));cc.set_source_surface(z);cc.paint();q.write_to_png('/tmp/fotos/velo.png');est('empieza');wait(2500);est('en marcha');shot('2-cine')
subprocess.Popen(['notify-send','-a','Chat','Ana','hola']);wait(900);est('aviso en la película');
di(p,'pause');wait(2900);est('pausa');di(p,'play');wait(2900);est('sigue')
from bridge import run
g=run('return workspace.screens.map(s=>[s.name,s.geometry.x,s.geometry.y,s.geometry.width]);');print(g)
R.go(g[0][1]+300,300,wait);wait(900);est('ratón en la otra');R.go(g[1][1]+600,400,wait);wait(4000);est('ratón de vuelta')
R.go(g[0][1]+320,320,wait);wait(9500);est('ratón quieto en la otra')
run("const w=workspace.windowList().find(w=>w.caption==='trabajo');workspace.activeWindow=w;return 1;");wait(9000);est('trabajando en la otra');shot('3-trabajo')
R.go(g[1][1]+600,420,wait);R.click();wait(3500);est('clic en la película')
di(p,'off');wait(900);est('sale de pantalla completa');shot('4-fin');di(p,'fin');wait(900);est('cerrada')
q=peli('un-juego','mudo');wait(3000);est('juego');di(q,'fin');wait(700)
p=peli('google-chrome','mpris','0');wait(3800);est('en la primera');isla.lock(True);est('bloqueado');isla.lock(False);wait(2500);est('vuelve');p.kill();wait(1200);est('muerto a la fuerza')
P.stop_motor();print('errores',len(bad),flush=True);os._exit(0)
""")
