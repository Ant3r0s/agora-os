"""Qué guarda KDE al compartir pantalla: se mira lo que viaja."""
src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
def va(h):
    os.environ['XDG_CURRENT_DESKTOP']='KDE';os.environ['XDG_SESSION_TYPE']='wayland'
    subprocess.run(['dbus-update-activation-environment','WAYLAND_DISPLAY','XDG_CURRENT_DESKTOP','XDG_SESSION_TYPE','XDG_RUNTIME_DIR','QT_QPA_PLATFORM'])
    log=open('/tmp/fotos/g.log','w');go=lambda *a:subprocess.Popen(a,stdout=log,stderr=subprocess.STDOUT)
    for x in ('pipewire','wireplumber'):go(x);T(500)
    mon=subprocess.Popen(['dbus-monitor','--session',"interface='org.freedesktop.impl.portal.ScreenCast'","interface='org.freedesktop.impl.portal.Session'","type='method_return'"],stdout=open('/tmp/fotos/mon.log','w'))
    go('/usr/bin/python','-c',APP%('uno','uno','Uno'));T(1500)
    from gi.repository import Gio,GLib
    bus=Gio.bus_get_sync(Gio.BusType.SESSION);K='org.freedesktop.impl.portal.desktop.kde';P='/org/freedesktop/portal/desktop';I='org.freedesktop.impl.portal.ScreenCast'
    V=GLib.Variant;ses='/org/freedesktop/portal/desktop/session/x/uno'
    def call(m,sig,args,done=None):
        if done:return bus.call(K,P,I,m,V(sig,args),None,0,40000,None,done)
        return bus.call_sync(K,P,I,m,V(sig,args),None,0,20000,None).unpack()
    print(call('CreateSession','(oosa{sv})',('/org/freedesktop/portal/desktop/request/x/a',ses,'prueba',{})))
    print(call('SelectSources','(oosa{sv})',('/org/freedesktop/portal/desktop/request/x/b',ses,'prueba',{'types':V('u',3),'multiple':V('b',True),'persist_mode':V('u',2),'cursor_mode':V('u',2)})))
    got=[]
    def back(b,res):
        try:got.append(b.call_finish(res).print_(True))
        except Exception as e:got.append(repr(e))
    call('Start','(oossa{sv})',('/org/freedesktop/portal/desktop/request/x/c',ses,'prueba','',{}),back)
    T(4000);S=h.windows[0].output_name;foto.shot('p1',S)
    r=Raton()
    for n,xy in enumerate((os.environ.get('Q') or '').split(';')):
        if xy:r.go(*map(int,xy.split(',')),T);r.click();T(900);foto.shot(f'p{n+2}',S)
    T(1500);print('START',got);print(call.__name__);T(300);mon.terminate()
    return 100
base.go([('',va)])
