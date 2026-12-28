"""Las teclas, pulsadas: F12 baja la terminal, Alt+Espacio busca, Meta+I ajustes, Meta+W ventanas."""
src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
def va(h):
    L=os.path.expanduser('~/.local/share/nimbo-centro');X=os.path.expanduser('~/.local/share/taller/register-kwin-script')
    os.makedirs('/tmp/bin2',exist_ok=True);open('/tmp/bin2/systemd-run','w').write('#!/bin/bash\nwhile [[ "$1" == --* ]]; do shift; done\nexec "$@"\n');os.chmod('/tmp/bin2/systemd-run',0o755);os.environ['PATH']='/tmp/bin2:'+os.environ['PATH']
    from PyQt6.QtDBus import QDBusConnection
    print('nombre',QDBusConnection.sessionBus().interface().isServiceRegistered('org.nimbo.Centro').value())
    for n,f in (('nimbo-espacios','espacios.js'),('nimbo-centro-atajos','atajos.js')):print(subprocess.run([X,n,L+'/'+f],capture_output=True,text=True).returncode)
    T(1200);d=subprocess.run(['python3',L+'/atajos_kde.py'],capture_output=True,text=True);print('reparto',d.returncode,d.stderr[-300:])
    r=Raton();S=h.windows[0].output_name;said=[]
    real_util=h.bridge.Utensilio
    def combo(*ks):
        for k in ks:r.say('k %d'%k);T(50)
        for k in reversed(ks):r.say('l %d'%k);T(40)
    combo(88);T(2500);foto.shot('k-f12',S)
    for k in (18,46,35,24):combo(k)
    T(300);combo(88);T(700);foto.shot('k-f12-fuera',S)
    combo(88);T(700);foto.shot('k-f12-vuelve',S);combo(88);T(400)
    combo(125,17);T(1200);foto.shot('k-meta-w',S);print('pagina',h.windows[0].stack.currentWidget().__class__.__name__ if hasattr(h.windows[0],'stack') else '')
    combo(56,57);T(1200);foto.shot('k-alt-espacio',S)
    combo(1);combo(125,23);T(3500);foto.shot('k-meta-i',S);print('abiertas',[m.get('app') for m in h.native.clients.values()])
    return 100
base.go([('',va)])
