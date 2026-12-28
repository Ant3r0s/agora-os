"""La cámara de los gestos unida a una ventana: arrastrarla a cada borde, estirarla, dos ventanas, minimizar, maximizar y apagarla."""
src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
(Path.home()/'.config/nimbo/ojo.json').unlink(missing_ok=True)
ON=Path(os.environ['XDG_RUNTIME_DIR'])/'nimbo-gestos-encendidos'
def cam():return json.loads(Path('/tmp/ojo.json').read_text())
def lap(a,b):return max(0,min(a[0]+a[2],b[0]+b[2])-max(a[0],b[0]))*max(0,min(a[1]+a[3],b[1]+b[3])-max(a[1],b[1]))
def va(h):
    w=h.windows[0];w.page('workspace');T(900);v=w.pages['workspace'];o=w.sc.geometry().topLeft();R=Raton();W,H=w.width(),w.height()
    ps=[subprocess.Popen(['python3','-c',APP.replace('%s','Uno')])];opened(h)
    ON.touch();E=subprocess.Popen(['python3','-u','/tmp/caja/ojo_falso.py'],env={**os.environ,'GDK_BACKEND':'wayland'},stdout=open('/tmp/fotos/ojo.log','w'),stderr=subprocess.STDOUT)
    for _ in range(60):
        if Path('/tmp/ojo.json').exists():break
        T(100)
    T(1500)
    def say(n,shot=True):
        T(900);c=cam();rs=real(h);on=[k for k in h.native.tiles[w.output_name]]
        n0=[v.frames()[k][1].getRect()[2:] for k in on if k in v.frames()];bad=[];fit=all(h.native.fits(rs[k],h.native.tiles[w.output_name][k]) for k in on)
        print(f'{n:24} unida' if c['unida'] else f'{n:24} suelta',c['caja'],'ventanas',[rs[k] for k in on],'enteras' if all(tuple(rs[k][2:])==tuple(m) for k,m in zip(on,n0)) else 'ENCOGE '+str(n0),'' if fit else 'MAL SITIO',flush=True)
        if shot:bg(lambda:foto.shot(n.replace(' ','-'),w.output_name))
    def drag(x,y,n,shot=True):
        a=cam()['caja'];c=(a[0]+a[2]//2,a[1]+a[3]//2);R.go(c[0]-9,c[1]-6,T);R.drag(c,(o.x()+x,o.y()+y),T);R.go(o.x()+W//2,o.y()+H//2,T);say(n,shot)
    A=os.environ.get('P')!='b'
    if A:say('0 en su sitio')
    if A:
        drag(W-110,int(H*.45),'1 derecha');drag(80,int(H*.3),'2 izquierda');drag(W-90,H-150,'2b esquina');drag(W//2,150 if H>900 else 118,'3 arriba');drag(int(W*.3),H-170,'4 abajo')
        drag(W//2,H//2,'5 en medio suelta');drag(W-100,int(H*.5),'6 derecha otra vez',False)
        for high in (170,270):
            subprocess.run(['gdbus','call','--session','--dest','org.nimbo.Ojo','--object-path','/Ojo','--method','org.nimbo.Ojo.Orden',f'talla:{high}'],stdout=subprocess.DEVNULL);say(f'7 talla {high}')
        a=cam()['caja'];R.drag((a[0]+10,a[1]+10),(a[0]+90,a[1]+55),T);say('8 esquina estirada',False)
        E.kill();[p.kill() for p in ps];return 300
    drag(W-100,int(H*.5),'6 derecha',False)
    ps.append(subprocess.Popen(['python3','-c',APP.replace('%s','Dos')]));opened(h,2);say('9 otra delante',False);v.spread();say('10 dos ventanas')
    k=h.native.eye['key'];h.native.minimize(k);say('11 minimizada la suya',False);h.bridge.Select(k);T(600)
    for x in list(h.native.clients):h.native.minimize(x)
    say('12 ninguna ventana');h.bridge.Select(k);say('13 vuelve',False)
    h.native.maximize(k);T(900);say('14 maximizada',False);h.native.maximize(k,False);T(900);say('15 restaurada',False)
    w.page('control');say('16 en Tu dia',False);w.page('workspace');say('17 de vuelta',False)
    v.roomy(True);say('18 todo el hueco');v.roomy(False)
    if len(h.windows)>1:
        z=h.windows[1];zo=z.sc.geometry().topLeft();a=cam()['caja'];print('otra pantalla: la unida no se va con el raton',cam()['unida'])
    ON.unlink();E.kill();T(1500);print('apagada',h.native.eye,real(h)[k],flush=True)
    ON.touch();E=subprocess.Popen(['python3','-u','/tmp/caja/ojo_falso.py'],env={**os.environ,'GDK_BACKEND':'wayland'});T(2500);say('19 encendida de nuevo',False)
    subprocess.run(['gdbus','call','--session','--dest','org.nimbo.Ojo','--object-path','/Ojo','--method','org.nimbo.Ojo.Orden','casa'],stdout=subprocess.DEVNULL);say('20 a su sitio',False)
    subprocess.run(['gdbus','call','--session','--dest','org.nimbo.Ojo','--object-path','/Ojo','--method','org.nimbo.Ojo.Orden','une:izquierda'],stdout=subprocess.DEVNULL);say('21 unir desde el menu',False)
    E.kill()
    for p in ps:p.kill()
    return 300
base.go([('',va)])
