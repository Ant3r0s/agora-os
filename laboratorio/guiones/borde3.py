"""Estirar un programa por SU borde (el invisible de fuera). ¿Se entera el marco?"""
src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
def va(h):
    log=open('/tmp/fotos/apps.log','w');env={**os.environ,'QT_QPA_PLATFORM':'','XDG_CURRENT_DESKTOP':'KDE'}
    subprocess.run([str(Path.home()/'.local/share/taller/register-kwin-script'),'nimbo-espacios',str(Path.home()/'.local/share/nimbo-centro/espacios.js')],capture_output=True)
    w=h.windows[0];w.page('workspace');R=Raton();v=w.pages['workspace']
    p=subprocess.Popen(['electron43','--no-sandbox','--ozone-platform=wayland','/tmp/caja/miniapp'],stdout=log,stderr=log,env=env);opened(h);T(3000)
    k=next(iter(h.native.clients))
    def where(n):
        r=real(h).get(k);t=h.native.tiles[w.output_name].get(k);print(f'{n:22}',r,'EN SU MARCO' if h.native.fits(r,t) else 'FUERA '+str(t),'naranja',[s for s,e in v.edges.items() if e.hot or e.start is not None],flush=True)
    q=subprocess.Popen(['electron43','--no-sandbox','--user-data-dir=/tmp/otra','--ozone-platform=wayland','/tmp/caja/miniapp'],stdout=log,stderr=log,env=env);opened(h,2);v.spread();T(1500)
    def both(n):
        r=real(h);t=h.native.tiles[w.output_name];print(f'{n:22}',[(r[k],'OK' if k in t and h.native.fits(r[k],t[k]) else 'FUERA '+str(t.get(k))) for k in h.native.clients],'junta',[s for s,e in v.seams.items() if e.hot],'borde',[s for s,e in v.edges.items() if e.hot],flush=True)
    import espacio_vista as E;o=E.Workspace.graze
    def g(self,*a):
        o(self,*a);print('   roza',a[1:],self.grips(*a) if a and a[0] else None,[(k,e.hot,e.underMouse(),e.geometry().getRect()) for k,e in self.seams.items()],flush=True)
    E.Workspace.graze=g
    both('dos');a=min(h.native.clients,key=lambda k:real(h)[k][0]);b=max(h.native.clients,key=lambda k:real(h)[k][0])
    def drag(x,y,X,Y,n,key=0):
        if key:R.say(f'd {key}') if 0 else None
        R.go(x,y,T);T(300);both(n+' encima');R.say('d 272');T(150);R.go(X,Y,T,24,25);T(250);both(n+' en la mano');bg(lambda:foto.shot(n.replace(' ','-'),w.output_name));R.say('u 272');T(900);both(n)
    x,y,W,H=real(h)[a];drag(x+W+4,y+H//2,x+W+150,y+H//2,'junta desde la izq')
    x,y,W,H=real(h)[b];drag(x-4,y+H//2,x-200,y+H//2,'junta desde la der')
    x,y,W,H=real(h)[b];drag(x+W+4,y+H//2,x+W-100,y+H//2,'borde de fuera')
    x,y,W,H=real(h)[a];drag(x+W+4,y+H+4,x+W+60,y+H-60,'junta y borde')
    p.kill();q.kill();return 200
base.go([('',va)])
