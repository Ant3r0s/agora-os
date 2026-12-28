"""Qué mira Chrome para sus botones. P: Q=quitados antes de abrir, D=escritorio que cree."""
src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
import cabeceras
def va(h):
    P=os.environ['P'];log=open('/tmp/fotos/apps.log','w');env={**os.environ,'QT_QPA_PLATFORM':'','XDG_CURRENT_DESKTOP':'KDE' if 'k' in P else 'GNOME','KDE_SESSION_VERSION':'6'}
    h.native.heads=lambda:None;w=h.windows[0];w.page('workspace')
    subprocess.run(['gsettings','set',*cabeceras.KEY,cabeceras.USUAL]);cabeceras.follow() if 'q' in P else None
    if 'r' in P:(Path.home()/'.config/kwinrc').open('a').write('\n[org.kde.kdecoration2]\nButtonsOnLeft=\nButtonsOnRight=\n')
    if 'i' in P:
        for v in '34':
            d=Path.home()/f'.config/gtk-{v}.0';d.mkdir(exist_ok=True);(d/'settings.ini').write_text('[Settings]\ngtk-decoration-layout=:\n')
    p=subprocess.Popen(['google-chrome-stable','--no-sandbox','--no-first-run','--ozone-platform=wayland','--user-data-dir=/tmp/perfil','about:blank'],stdout=log,stderr=log,env=env);opened(h);T(4000)
    bg(lambda:foto.shot('1',w.output_name));p.kill();return 200
base.go([('',va)])
