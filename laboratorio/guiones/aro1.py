"""El aro y el número en la barra, con la isla de verdad y copias de Archivos."""
src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
def va(h):
    A=Path.home()/'.local/share/nimbo-centro';p=subprocess.Popen(['python3',str(A/'isla.py')],stdout=open('/tmp/fotos/isla.log','w'),stderr=subprocess.STDOUT,env={**os.environ,'GDK_BACKEND':'wayland'});T(3500)
    w=h.windows[0];print('pasos',[r[0] for r in w.app_items() if isinstance(r,tuple)])
    from actividad import Actividad
    cut=[];a=Actividad('org.kde.dolphin','Copiando',para=lambda:cut.append(1));a.va(total=4_000_000_000,hecho=2_600_000_000,detalle='fotos',prisa=50_000_000)
    b=Actividad('google-chrome','Bajando',para=lambda:0);b.va(parte=.3);from gi.repository import Gio,GLib;keep=Gio.bus_get_sync(Gio.BusType.SESSION);keep.emit_signal(None,'/x','com.canonical.Unity.LauncherEntry','Update',GLib.Variant('(sa{sv})',('application://org.kde.konsole.desktop',{'count':GLib.Variant('x',7),'count-visible':GLib.Variant('b',True)})));T(2200);print('barra',w.dock.jobs)
    bg(lambda:foto.shot('aro',w.output_name))
    import raton;R=Raton();R.go(683,20,T);T(700);R.go(683+190-31,14+7+31,T);T(200);R.click();T(500);print('parar llega a Archivos',cut);R.go(300,400,T)
    b.acaba(fallo='Se ha cortado');a.acaba(True);T(900);print('al acabar',w.dock.jobs);bg(lambda:foto.shot('fin',w.output_name))
    import archivos,archivos_motor
    def fn(paso):
        paso.total=10
        for k in range(10):paso.check();paso.add(1,f'/x/foto{k}.jpg');time.sleep(.3)
    o=archivos.Obra('Comprimiendo',fn);end=[];o.ended.connect(end.append);o.start();T(2000);print('obra',w.dock.jobs);T(1700);print('obra fin',end,w.dock.jobs)
    p.kill();T(600);print('sin isla',w.dock.jobs);return 200
base.go([('',va)])
