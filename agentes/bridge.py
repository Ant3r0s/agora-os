"""KWin replies over DBus, with bounded GLib contexts and unique request paths."""
import json,threading,uuid
from gi.repository import Gio,GLib
from workspace import kwin
INTERFACE='org.taller.Mesa'
SCHEMA=Gio.DBusNodeInfo.new_for_xml(f'<node><interface name="{INTERFACE}"><method name="Resultado"><arg name="json" type="s" direction="in"/></method></interface></node>').interfaces[0]
_LOCAL=threading.local()
def _event_loop():
    if not hasattr(_LOCAL,'context'):
        _LOCAL.context=GLib.MainContext.new()
        _LOCAL.loop=GLib.MainLoop.new(_LOCAL.context,False)
    return _LOCAL.context,_LOCAL.loop

def run(body):
    context,loop=_event_loop();context.push_thread_default()
    connection=None;registration=None;timer=None;data=[]
    path='/org/taller/Mesa/r'+uuid.uuid4().hex
    try:
        connection=Gio.bus_get_sync(Gio.BusType.SESSION)
        owner=connection.call_sync('org.freedesktop.DBus','/org/freedesktop/DBus','org.freedesktop.DBus','GetNameOwner',GLib.Variant('(s)',('org.kde.KWin',)),GLib.VariantType.new('(s)'),Gio.DBusCallFlags.NONE,1500).unpack()[0]
        def reply(_conn,sender,_path,_interface,_method,parameters,invocation):
            if sender!=owner:
                invocation.return_dbus_error(INTERFACE+'.Sender','KWin debe enviar el resultado.');return
            try:data.append(json.loads(parameters.unpack()[0]))
            except ValueError:data.append({'error':'KWin devolvió un resultado ilegible.'})
            invocation.return_value(GLib.Variant('()',()));loop.quit()
        registration=connection.register_object(path,SCHEMA,reply)
        code=f'''const report = result => callDBus({json.dumps(connection.get_unique_name())},{json.dumps(path)},"{INTERFACE}","Resultado",JSON.stringify(result));
try{{report((()=>{{{body}}})());}}catch(problem){{report({{error:String(problem)}});}}'''
        kwin(code)
        timer=GLib.timeout_source_new(2500)
        timer.set_callback(lambda *_:(loop.quit(),False)[1]);timer.attach(context)
        loop.run()
    finally:
        if timer is not None:
            timer.destroy()
            # Release the callback closure even when the GLib wrapper survives a GC cycle.
            timer.set_callback(lambda *_:False)
        if registration is not None:connection.unregister_object(registration)
        for _ in range(16):
            if not context.pending():break
            context.iteration(False)
        context.pop_thread_default()
    if not data:raise RuntimeError('KWin no devolvió el resultado.')
    result=data[0]
    if isinstance(result,dict) and 'error' in result:raise RuntimeError(result['error'])
    return result
