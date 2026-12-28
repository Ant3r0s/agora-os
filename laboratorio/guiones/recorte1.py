"""El selector de vidrio: arrastrar, tocar, Intro, Esc y botón derecho, con ratón de verdad. Y Capturas entera."""
src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
def va(h):
    here=Path(__import__('espacios').__file__).parent;env={**os.environ,'QT_QPA_PLATFORM':'','GDK_BACKEND':'wayland','XDG_CURRENT_DESKTOP':'KDE'}
    d=Path.home()/'.local/share/applications';d.mkdir(parents=True,exist_ok=True)
    import propios;propios.spectacle(True);subprocess.run(['kbuildsycoca6'],capture_output=True);print('oculto',(d/'org.kde.spectacle.desktop').read_text().splitlines()[:2],flush=True)
    w=h.windows[0];w.page('workspace');R=Raton()
    p=subprocess.Popen(['python3','-c',APP.replace('%s','Uno')]);opened(h);k=next(iter(h.native.clients));print('ventana',real(h)[k],flush=True)
    from PyQt6.QtGui import QImage
    out=Path('/tmp/fotos/trozo.png')
    def ask(n,do,shot=None):
        out.unlink(missing_ok=True);t=time.time();q=subprocess.Popen(['/usr/bin/python',str(here/'recorte.py'),str(out)],env=env,stderr=open('/tmp/fotos/rec.log','a'));T(2600)
        if q.poll() is not None:print(n,'NO SALE',q.returncode,flush=True);return
        do()
        for _ in range(60):
            if q.poll() is not None:break
            T(50)
        i=QImage(str(out));print(f'{n:14} código',q.poll(),'imagen',(i.width(),i.height()) if not i.isNull() else None,flush=True)
        if n=='arrastrar':out.rename('/tmp/fotos/trozo-bueno.png')
        if q.poll() is None:q.kill()
    def drag():
        R.go(300,200,T);R.say('d 272');T(120);R.go(700,500,T,16,20);T(200);bg(lambda:foto.shot('arrastrando',w.output_name));R.say('u 272')
    def touch():R.go(600,400,T);T(300);bg(lambda:foto.shot('tocando',w.output_name));R.click()
    def key(c):
        def go():R.go(500,300,T);R.say(f'k {c}') ;T(100)
        return go
    ask('arrastrar',drag);ask('tocar',touch);ask('botón derecho',lambda:(R.go(500,300,T),R.click(True)))
    ask('tocar fuera',lambda:(R.go(1340,740,T),T(200),R.click()))
    log=open('/tmp/fotos/cap.log','w');q=subprocess.Popen(['/usr/bin/python',str(here/'capturas.py'),'zona'],env=env,stdout=log,stderr=log);T(4200)
    R.go(250,150,T);R.say('d 272');T(120);R.go(800,520,T,16,20);T(150);R.say('u 272');T(3500)
    print('ventanas',[m.get('app') for m in h.native.clients.values()],flush=True);bg(lambda:foto.shot('capturas',w.output_name));q.kill();p.kill();return 200
base.go([('',va)])
