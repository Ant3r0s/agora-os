"""Cambiar tres veces la pieza de los gestos y abrir y cerrar una ventana: nadie viejo debe quejarse. P=antes|x"""
src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
def va(h):
    import vistas;from gi.repository import Gio,GLib
    w=h.windows[0];w.page('workspace');bus=Gio.bus_get_sync(Gio.BusType.SESSION)
    f={'antes':'/tmp/caja/gestos_antes.qml','control':'/tmp/caja/gestos_control.qml'}.get(os.environ.get('P')) or str(Path(vistas.__file__).with_name('gestos.qml'))
    def call(path,face,name,args=None):return bus.call_sync('org.kde.KWin',path,face,name,args,None,0,4000,None).unpack()
    S='org.kde.kwin.Scripting'
    for n in range(4):
        call('/Scripting',S,'unloadScript',GLib.Variant('(s)',('nimbo-gestos-panel',)));T(300)
        i=call('/Scripting',S,'loadDeclarativeScript',GLib.Variant('(ss)',(f,'nimbo-gestos-panel')))[0];call(f'/Scripting/Script{i}','org.kde.kwin.Script','run');T(500);print('cargada',f,i,flush=True)
    p=subprocess.Popen(['python3','-c',APP.replace('%s','Uno')]);opened(h);p.kill();T(1200)
    print('sigue puesta',call('/Scripting',S,'isScriptLoaded',GLib.Variant('(s)',('nimbo-gestos-panel',))),flush=True);return 200
base.go([('',va)])
