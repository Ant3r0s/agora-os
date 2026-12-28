"""Cabeceras propias: botones fuera y vuelta, y agarrarlas mueve la ventana de vidrio. P=a electron+gtk, P=b chrome."""
src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
import cabeceras
GTK="import gi;gi.require_version('Gtk','4.0');from gi.repository import Gtk;a=Gtk.Application(application_id='org.prueba.Gtk')\ndef f(a):\n w=Gtk.ApplicationWindow(application=a,title='Gtk');w.set_titlebar(Gtk.HeaderBar());w.set_default_size(500,300);w.present()\na.connect('activate',f);a.run()"
def lay():return subprocess.run(['gsettings','get',*cabeceras.KEY],capture_output=True,text=True).stdout.strip()
def va(h):
    log=open('/tmp/fotos/apps.log','w');env={**os.environ,'QT_QPA_PLATFORM':'','XDG_CURRENT_DESKTOP':'KDE'}
    subprocess.run(['gsettings','set',*cabeceras.KEY,cabeceras.USUAL])
    from bridge import run
    r=subprocess.run([str(Path.home()/'.local/share/taller/register-kwin-script'),'nimbo-espacios',str(B/'espacios.js') if 'B' in globals() else str(Path.home()/'.local/share/nimbo-centro/espacios.js')],capture_output=True,text=True);print('guion',r.returncode,r.stderr[-200:])
    h.native.loose=None;H0=h.native.heads;h.native.heads=lambda:None
    w=h.windows[0];w.page('workspace');T(700);v=w.pages['workspace'];R=Raton();ps=[]
    if os.environ.get('P')=='b':cmd=['google-chrome-stable','--no-sandbox','--no-first-run','--ozone-platform=wayland','--user-data-dir=/tmp/perfil','about:blank']
    else:cmd=['electron43','--no-sandbox','--ozone-platform=wayland','/tmp/caja/miniapp']
    ps.append(subprocess.Popen(cmd,stdout=log,stderr=log,env=env));opened(h);T(3500)
    print('antes',lay(),[(m['app'],m['title']) for m in h.native.clients.values()],flush=True);bg(lambda:foto.shot('1-antes',w.output_name))
    h.native.heads=H0;h.native.loose=False;h.native.heads();T(2500);print('sin botones',lay(),flush=True);bg(lambda:foto.shot('2-sin',w.output_name))
    def where(n):print(f'{n:22}',{h.native.clients[k]['title']:x for k,x in real(h).items() if k in h.native.clients},'marcos',{h.native.clients[k]['title']:list(f[1].translated(v.port.mapToGlobal(QPoint(0,0))).getRect()) for k,f in v.frames().items()},'cogida',getattr(h.native,'grabbed',None),v.held,flush=True)
    where('una')
    k=v.current_id();x,y,W,Hh=real(h)[k];off=(x+W//2,y+(14 if os.environ.get('P')=='b' else 20))
    seen=[];t=__import__('PyQt6.QtCore',fromlist=['QTimer']).QTimer();t.timeout.connect(lambda:seen.append(real(h).get(k)) if False else None)
    R.go(*off,T);R.say('d 272');T(150);R.go(off[0]+150,off[1]+200,T,24,25);where('una, en la mano');bg(lambda:foto.shot('3-mano',w.output_name));R.say('u 272');T(900);where('una, soltada')
    ps.append(subprocess.Popen(['python3','-c',GTK],stdout=log,stderr=log,env=env));opened(h,2);T(1500);v.spread();T(1500);where('dos');bg(lambda:foto.shot('4-dos',w.output_name))
    k=next(k for k,m in h.native.clients.items() if m['title']!='Gtk');x,y,W,Hh=real(h)[k];a=(x+W//2,y+(14 if os.environ.get('P')=='b' else 20));to=(w.sc.geometry().x()+w.width()-(140 if x<w.width()//2-50 else w.width()-140),y+Hh//2)
    R.go(*a,T);R.say('d 272');T(150);R.go(*to,T,24,25);T(300);where('dos, en la mano');bg(lambda:foto.shot('5-mano',w.output_name));R.say('u 272');T(1100);where('dos, cambiadas')
    g=next((k for k,m in h.native.clients.items() if m['title']=='Gtk'),None)
    if g:h.native.detach(g);T(2600);print('una suelta',lay(),flush=True);bg(lambda:foto.shot('6-suelta',w.output_name))
    cabeceras.settings(quitar=False);cabeceras.follow();print('apagado',lay());cabeceras.settings(quitar=True);cabeceras.follow();print('encendido',lay(),cabeceras.settings(),flush=True)
    for p in ps:p.kill()
    return 300
base.go([('',va)])
