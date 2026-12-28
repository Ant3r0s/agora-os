"""Estirar un programa por SU borde (el invisible de fuera). ¿Se entera el marco?"""
src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
def va(h):
    log=open('/tmp/fotos/apps.log','w');env={**os.environ,'QT_QPA_PLATFORM':'','XDG_CURRENT_DESKTOP':'KDE'}
    subprocess.run([str(Path.home()/'.local/share/taller/register-kwin-script'),'nimbo-espacios',str(Path.home()/'.local/share/nimbo-centro/espacios.js')],capture_output=True)
    w=h.windows[0];w.page('workspace');R=Raton();v=w.pages['workspace']
    p=subprocess.Popen(['electron43','--no-sandbox','--ozone-platform=wayland','/tmp/caja/miniapp'],stdout=log,stderr=log,env=env);opened(h);T(3000)
    k=next(iter(h.native.clients))
    def where(n):
        r=real(h).get(k);t=h.native.tiles[w.output_name].get(k);print(f'{n:22}',r,'EN SU MARCO' if h.native.fits(r,t) else 'FUERA '+str(t),'naranja',[s for s,e in v.edges.items() if e.hot or e.lit],flush=True)
    where('abierta');from bridge import run
    print(run("const w=workspace.windowList().find(w=>String(w.internalId)==="+json.dumps(k)+");return [w.resizeable,w.moveable,String(w.bufferGeometry),String(w.frameGeometry),String(w.inputGeometry||'')];"),flush=True)
    for d in (-4,2,6,10,14):
        x,y,W,H=real(h)[k];R.go(x+W+d,y+H//2,T);T(350);where(f'raton a {d} del borde')
    for d in (3,):
        x,y,W,H=real(h)[k];R.go(x+W+d,y+H//2,T);R.say('d 272');T(150);R.go(x+W-160,y+H//2,T,24,25);T(200);where(f'tirando desde {d}');bg(lambda:foto.shot(f'tirando{d}',w.output_name));R.say('u 272');T(300);where('recien suelta');T(3000);where('tres segundos')
    def drag(x,y,X,Y,n,key=None,btn=272):
        R.go(x,y,T);R.say(f'd {btn}');T(150);R.go(X,Y,T,24,25);T(250);where(n+' (en la mano)');bg(lambda:foto.shot(n.replace(' ','-'),w.output_name));R.say(f'u {btn}');T(900);where(n)
    x,y,W,H=real(h)[k];drag(x+W+5,y+H+5,x+W-90,y+H-80,'esquina');x,y,W,H=real(h)[k];drag(x-5,y+H//2,x+100,y+H//2,'izquierda');x,y,W,H=real(h)[k];drag(x+W//2,y-5,x+W//2+3,y-60,'por arriba')
    x,y,W,H=real(h)[k];R.go(x+W+5,y+H//2,T);R.click();T(500);where('un toque')
    p.kill();return 200
base.go([('',va)])
