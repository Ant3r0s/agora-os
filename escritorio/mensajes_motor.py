"""Los SMS del móvil, por KDE Connect. Se leen y se mandan desde el móvil; aquí no se guarda ninguno. Sin Qt."""
import re
from pathlib import Path

from gi.repository import Gio, GLib

NAME, FACE = 'org.kde.kdeconnect', 'org.kde.kdeconnect.device.conversations'
PAGE = 60


class Problema(Exception):
    """Con palabras que se pueden enseñar."""


def bus():
    return Gio.bus_get_sync(Gio.BusType.SESSION)


def call(path, face, method, args=None, wait=8000):
    try:
        return bus().call_sync(NAME, path, face, method, args, None, Gio.DBusCallFlags.NO_AUTO_START, wait, None).unpack()
    except GLib.Error as error:
        raise Problema('El móvil no contesta. Mira que esté en la misma wifi y con KDE Connect abierto.') from error


def phones():
    import azul
    return [p for p in azul.phones() if p['on']]


def digits(number):
    """Para comparar: +34 600 11 22 33 y 600112233 son el mismo."""
    text = re.sub(r'\D', '', number)
    return text[-9:] if len(text) >= 9 else text


def read(raw):
    """Un mensaje de KDE Connect: (clase, texto, direcciones, fecha, tipo, leído, conversación, id, sim, adjuntos)."""
    try:
        _event, body, people, date, kind, seen, thread, ident, *rest = raw
        return {'texto': str(body), 'de': [str(p[0]) for p in people], 'fecha': int(date) / 1000, 'mio': int(kind) != 1, 'leido': bool(seen), 'hilo': int(thread), 'id': int(ident),
                'adjuntos': len(rest[1]) if len(rest) > 1 else 0}
    except (TypeError, ValueError, IndexError):
        return None


def threads(path):
    """El último de cada conversación, lo nuevo primero."""
    rows = [read(m) for m in call(path, FACE, 'activeConversations')[0]]
    last = {}
    for r in rows:
        if r and (r['hilo'] not in last or r['fecha'] > last[r['hilo']]['fecha']):
            last[r['hilo']] = r
    return sorted(last.values(), key=lambda r: -r['fecha'])


def ask_threads(path):
    call(path, FACE, 'requestAllConversationThreads')


def ask_thread(path, thread, start=0):
    call(path, FACE, 'requestConversation', GLib.Variant('(xii)', (thread, start, start + PAGE)))


def reply(path, thread, text):
    call(path, FACE, 'replyToConversation', GLib.Variant('(xsav)', (thread, text, [])))


def write(path, number, text):
    call(path, FACE, 'sendWithoutConversation', GLib.Variant('(avsav)', ([GLib.Variant('(s)', (number,))], text, [])))


def listen(path, got):
    """got(mensaje) con cada uno que llega o que el móvil va mandando. Devuelve cómo dejar de oír."""
    link = bus()

    def heard(_bus, _who, _path, _face, name, args):
        if name in ('conversationCreated', 'conversationUpdated'):
            row = read(args.unpack()[0])
            if row:
                got(row)
    ident = link.signal_subscribe(NAME, FACE, None, path, None, Gio.DBusSignalFlags.NONE, heard)
    return lambda: link.signal_unsubscribe(ident)


def book():
    """{número: nombre} de los contactos que el móvil ha pasado y de los tuyos de Ágora."""
    names = {}
    for folder in (Path.home() / '.local/share/kpeoplevcard', Path.home() / '.local/share/nimbo-contactos'):
        for card in list(folder.rglob('*.vc[fa]*'))[:4000] if folder.is_dir() else ():
            try:
                text = card.read_text(errors='replace')
            except OSError:
                continue
            who = re.search(r'(?m)^FN[^:]*:(.+)$', text)
            for tel in re.findall(r'(?m)^(?:item\d+\.)?TEL[^:]*:(?:tel:)?(.+)$', text) if who else ():
                names[digits(tel)] = who[1].strip().replace('\\,', ',')
    return names


def called(people, names):
    return ', '.join(names.get(digits(p)) or p for p in people[:4]) or 'Sin número'
