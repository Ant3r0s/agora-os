"""Foto de una pantalla del escritorio de pruebas, con lo que haya encima (capas incluidas)."""
import os
import threading


def shot(name, output='Virtual-0'):
    from gi.repository import Gio, GLib
    from PIL import Image
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    r, w = os.pipe()
    fds = Gio.UnixFDList.new()
    k = fds.append(w)
    os.close(w)
    data = []
    t = threading.Thread(target=lambda: data.append(open(r, 'rb').read()))
    t.start()
    got, _ = bus.call_with_unix_fd_list_sync('org.kde.KWin', '/org/kde/KWin/ScreenShot2', 'org.kde.KWin.ScreenShot2', 'CaptureScreen', GLib.Variant('(sa{sv}h)', (output, {'hide-caller-windows': GLib.Variant('b', False)}, k)), None, 0, 8000, fds, None)
    del fds
    t.join(6)
    m = got.unpack()[0]
    Image.frombuffer('RGBA', (m['width'], m['height']), data[0], 'raw', 'BGRA', m['stride'], 1).convert("RGB").save(f'/tmp/fotos/{name}.png')
    print('foto', name, flush=True)


def draw(name, widget, paint, scale=1.5, back=(.55, .62, .6)):
    """Lo que pinta una ventana de GTK, sin pasar por KWin: en la caja no hay gráfica y capturar lo cierra."""
    import cairo
    w, h = widget.get_size_request()
    base = cairo.ImageSurface(cairo.FORMAT_ARGB32, round(w * scale), round(h * scale))
    c = cairo.Context(base)
    c.scale(scale, scale)
    paint(None, c)
    out = cairo.ImageSurface(cairo.FORMAT_ARGB32, round(w * scale), round(h * scale))
    c = cairo.Context(out)
    c.set_source_rgb(*back)
    c.paint()
    c.set_source_surface(base, 0, 0)
    c.paint()
    out.write_to_png(f'/tmp/fotos/{name}.png')
    print('foto', name, flush=True)
