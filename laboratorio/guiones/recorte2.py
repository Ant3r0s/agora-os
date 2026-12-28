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
    subprocess.run([str(Path.home()/'.local/share/taller/register-kwin-script'),'nimbo-espacios',str(here/'espacios.js')],capture_output=True)
    def key(c):
        def go():R.go(500,300,T);T(200);R.say(f'k {c}');T(60);R.say(f'l {c}')
        return go
    ask('Intro',key(28));ask('Esc',key(1))
    if len(h.windows)>1:
        o=h.windows[1].sc.geometry()
        def other():R.go(o.x()+100,o.y()+150,T);R.say('d 272');T(120);R.go(o.x()+350,o.y()+350,T,16,20);T(200);bg(lambda:foto.shot('otra',h.windows[1].output_name));R.say('u 272')
        ask('en la otra',other)
    sys.path.append(str(Path.home()/'.local/share/taller'));import nimbo_texto,threading as th;got=[];t=th.Thread(target=lambda:got.append(nimbo_texto.pick(Path('/tmp/fotos/letras.png'))));t.start();T(2600)
    R.go(20,85,T);R.say('d 272');T(120);R.go(500,200,T,16,20);T(100);R.say('u 272');T(1500);print('copiar texto: elegido',got,flush=True)
    log=open('/tmp/fotos/cap.log','w');q=subprocess.Popen(['/usr/bin/python',str(here/'capturas.py'),'zona'],env=env,stdout=log,stderr=log);T(4200)
    R.go(250,150,T);R.say('d 272');T(120);R.go(800,520,T,16,20);T(150);R.say('u 272');T(5500)
    k=[k for k,m in h.native.clients.items() if 'apturas' in str(m)];print('Capturas en su marco',[(real(h).get(x),h.native.tiles[h.native.clients[x]['screen']].get(x)) for x in k],flush=True)
    print('ventanas',[m.get('app') for m in h.native.clients.values()],flush=True);bg(lambda:foto.shot('capturas',w.output_name));q.kill();p.kill();return 200
base.go([('',va)])
