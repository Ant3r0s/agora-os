"""El permiso de vidrio de punta a punta: diálogo, KDE por detrás, permiso guardado, cancelar, fallo."""
src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
def va(h):
    L=os.path.expanduser('~/.local/share/nimbo-centro')
    os.environ['XDG_CURRENT_DESKTOP']='KDE';os.environ['XDG_SESSION_TYPE']='wayland'
    subprocess.run(['dbus-update-activation-environment','WAYLAND_DISPLAY','XDG_CURRENT_DESKTOP','XDG_SESSION_TYPE','XDG_RUNTIME_DIR','QT_QPA_PLATFORM'])
    log=open('/tmp/fotos/g.log','w');go=lambda *a:subprocess.Popen(a,stdout=log,stderr=subprocess.STDOUT)
    for x in ('pipewire','wireplumber'):go(x);T(400)
    P2=go('/usr/bin/python',L+'/portal_pantalla.py')
    if os.environ.get('P')!='solo':go('/usr/bin/python','-c',APP%('uno','uno','Uno'));T(1800)
    from gi.repository import Gio,GLib
    bus=Gio.bus_get_sync(Gio.BusType.SESSION);K='org.freedesktop.impl.portal.desktop.nimbopantalla';P='/org/freedesktop/portal/desktop';I='org.freedesktop.impl.portal.ScreenCast'
    V=GLib.Variant;n=[0];S=h.windows[0].output_name;r=Raton()
    for name in ('AvailableSourceTypes','AvailableCursorModes','version'):
        out=[];bus.call(K,P,'org.freedesktop.DBus.Properties','Get',V('(ss)',(I,name)),None,0,5000,None,lambda b,x:out.append(b.call_finish(x).unpack()));T(500);print(name,out)
    closed=[]
    def ask(label,clicks,restore=None,multiple=True,persist=2,wait=3500):
        n[0]+=1;ses=f'{P}/session/x/s{n[0]}';got=[]
        def call(m,sig,args,done=None):
            box=[]
            def back(b,x):
                try:box.append(b.call_finish(x))
                except Exception as e:box.append(repr(e))
            bus.call(K,P,I,m,V(sig,args),None,0,40000,None,back)
            return box
        bus.signal_subscribe(K,'org.freedesktop.impl.portal.Session','Closed',ses,None,0,lambda *_:closed.append(label))
        a=call('CreateSession','(oosa{sv})',(f'{P}/request/x/a{n[0]}',ses,'org.nimbo.Navegador',{}));T(500)
        o={'types':V('u',3),'multiple':V('b',multiple),'cursor_mode':V('u',2)}
        if persist:o['persist_mode']=V('u',persist)
        if restore:o['restore_data']=restore
        b=call('SelectSources','(oosa{sv})',(f'{P}/request/x/b{n[0]}',ses,'org.nimbo.Navegador',o));T(200)
        t=time.time();c=call('Start','(oossa{sv})',(f'{P}/request/x/c{n[0]}',ses,'org.nimbo.Navegador','',{}));T(wait);foto.shot(label,S)
        for xy in clicks:r.go(*xy,T);r.click();T(400)
        if clicks:foto.shot(label+'-b',S)
        T(1500);x=c[0] if c else 'sin respuesta'
        print(label,[y if isinstance(y,str) else y.unpack()[0] for y in (*a,*b)],'→',x if isinstance(x,str) else (x.unpack()[0],{k:(v if k!='restore_data' else '…') for k,v in x.unpack()[1].items()}))
        rd=None
        if not isinstance(x,str):
            d=x.get_child_value(1)
            for k in range(d.n_children()):
                if d.get_child_value(k).get_child_value(0).get_string()=='restore_data':rd=d.get_child_value(k).get_child_value(1).get_variant()
        bus.call(K,ses,'org.freedesktop.impl.portal.Session','Close',None,None,0,5000,None,lambda b,x:None);T(300)
        return rd
    Q=[tuple(map(int,x.split(','))) for x in (os.environ.get('Q') or '').split(';') if x]
    exec(open('/tmp/caja/permiso1_'+(os.environ.get('P') or 'mira')+'.py').read())
    print('vivo',P2.poll(),'cierres',closed)
    return 100
base.go([('',va)])
