#!/usr/bin/python
"""Los programas propios de Ágora en lugar de los de siempre, que siguen instalados.

    propios.py --poner      Archivos abre las carpetas, el Visor fotos, PDF, vídeos y comprimidos, el Editor los textos; la terminal es la de Ágora,
                            y arrancan la gota, la memoria de carpetas, el correo y la vigilancia de webs
    propios.py --quitar     todo como estaba antes, sin borrar nada tuyo
    propios.py --repetidos  solo quita del menú los de KDE que ya tienen uno de Ágora
    propios.py --estado
"""
import json
import subprocess
import sys
from pathlib import Path

HERE, HOME = Path(__file__).resolve().parent, Path.home()
LIVE = HOME / '.local/share/nimbo-centro'
STATE = HOME / '.local/state/nimbo/propios.json'
FILES, TERM, WEB = 'org.nimbo.Archivos', 'org.nimbo.Terminal', 'org.nimbo.Navegador'
VIEW, EDIT, MAIL, WATCH, SHOT = 'org.nimbo.Visor', 'org.nimbo.Editor', 'org.nimbo.Correo', 'org.nimbo.Monitor', 'org.nimbo.Capturas'
DATES, NOTES, PEOPLE, MUSIC, PHOTOS, TODAY = ('org.nimbo.' + x for x in ('Agenda', 'Notas', 'Contactos', 'Musica', 'Fotos', 'Hoy'))
TUNE, SUMS, CLOCK, KEYS, PICK, HELLO = ('org.nimbo.' + x for x in ('Ajustes', 'Calculadora', 'Reloj', 'Llaves', 'Elegir', 'Bienvenida'))
DISKS, SKY, BOARD, FACES, NEAR = ('org.nimbo.' + x for x in ('Discos', 'Tiempo', 'Pizarra', 'Emojis', 'Cerca'))
TYPE, TEXTS, STORE = 'org.nimbo.Tipografia', 'org.nimbo.Mensajes', 'org.nimbo.Tienda'
PORTAL = 'org.freedesktop.impl.portal.desktop.nimbo'
OLD = {'org.kde.dolphin': FILES, 'org.kde.konsole': TERM, 'org.kde.spectacle': SHOT}
# Lo que antes era una ventana de KDE y ahora tiene sitio en los Ajustes de Ágora
KCM = {'kcm_' + name: part for part, names in {
    'red': 'networkmanagement proxy mobile_hotspot mobile_wired mobile_wifi cellular_network', 'aparatos': 'bluetooth mouse touchpad keyboard gamecontroller touchscreen tablet bolt', 'teclas': 'keys', 'sonido': 'pulseaudio soundtheme audio_information',
    'pantallas': 'kscreen nightlight nighttime', 'aspecto': 'fonts animations colors icons style lookandfeel wallpaper fontinst', 'energia': 'powerdevilprofilesconfig energyinfo mobile_power', 'bloqueo': 'firewall screenlocker krdpserver',
    'programas': 'componentchooser filetypes autostart updates app-permissions desktoppaths recentFiles smserver', 'imprimir': 'printer_manager', 'facil': 'access cursortheme virtualkeyboard plasmakeyboard regionandlang',
    'persona': 'users', 'equipo': 'about-distro disks clock solid_actions device_automounter firmware_security block_devices usb cpu vulkan egl glx wayland xserver kwinsupportinfo network interrupts vaapi opencl memory pci sensors edid'}.items() for name in names.split()}
# Ajustes de piezas que Ágora no usa: Plasma, sus paneles y KRunner, o lo que ya decide el escritorio de vidrio. Ni se ofrecen ni se tocan.
GONE = {'kcm_' + name for name in ('activities workspace kwinscreenedges kwintouchscreen kwindecoration kwin_virtualdesktops desktoptheme splashscreen kwintabbox landingpage plasmasearch qtquicksettings kwin_scripts kwinrules kwin_effects '
                                   'kwinoptions kwinxwayland kup kded notifications feedback webshortcuts spellchecking kaccounts baloofile samba plasmalogin').split()}
UNITS = HOME / '.config/systemd/user'
ENABLED = ('nimbo-gota.service', 'nimbo-marea.timer', 'nimbo-dia.service', 'nimbo-penumbra.service', 'nimbo-correo.timer', 'nimbo-vigila.timer', 'nimbo-agenda.timer', 'nimbo-hoy.timer', 'nimbo-novedades.timer')
LATER = ('nimbo-bienvenida.service',)                     # se activa, pero sale al entrar la próxima vez, no ahora en medio de lo que hagas
# Lo que abre cada uno. Los .docx, que se abrían con el editor de libros, se ven en el Visor. Lo de LibreOffice, GIMP, Obsidian y las webs no cambia de dueño.
OPENS = {STORE: ['x-scheme-handler/appstream', 'application/vnd.flatpak.ref'],
         VIEW: ['image/' + x for x in 'png jpeg gif webp bmp svg+xml svg+xml-compressed tiff avif heic heif jxl vnd.microsoft.icon x-tga'.split()] + ['application/pdf']
         + ['video/' + x for x in 'mp4 x-matroska webm quicktime x-msvideo vnd.avi mpeg ogg x-ms-wmv x-flv 3gpp mp2t'.split()]
         + ['audio/' + x for x in 'mpeg ogg x-vorbis+ogg x-opus+ogg flac x-wav vnd.wave mp4 aac x-ms-wma x-aiff x-matroska'.split()]
         + ['application/' + x for x in 'zip x-7z-compressed vnd.rar x-rar x-tar x-compressed-tar gzip x-xz-compressed-tar x-bzip-compressed-tar x-bzip2-compressed-tar x-zstd-compressed-tar vnd.comicbook+zip'.split()]
         + ['application/vnd.openxmlformats-officedocument.wordprocessingml.document'],
         EDIT: ['text/plain', 'text/x-python', 'text/x-python3', 'text/css', 'text/javascript', 'application/javascript', 'application/json', 'application/toml', 'application/yaml', 'application/x-yaml', 'application/xml', 'text/xml',
                'application/x-shellscript', 'text/x-log', 'text/x-csrc', 'text/x-c++src', 'text/x-chdr', 'text/rust', 'text/x-lua', 'text/x-go', 'text/x-java', 'text/x-patch', 'application/sql'],
         MAIL: ['x-scheme-handler/mailto'], **({'com.google.Chrome': ['text/html', 'application/xhtml+xml']} if Path('/usr/share/applications/com.google.Chrome.desktop').is_file() else {}),
         TYPE: ['font/ttf', 'font/otf', 'font/collection', 'application/x-font-ttf', 'application/x-font-otf'], DATES: ['text/calendar'], PEOPLE: ['text/vcard', 'text/x-vcard']}


def on():
    try:
        return json.loads(STATE.read_text()).get('puestos') is True
    except (OSError, ValueError, AttributeError):
        return False


def pins(rows):
    """Los anclados de siempre, con los nuestros en el sitio de los que sustituyen."""
    names = OLD if on() else {new: old for old, new in OLD.items()}
    return list(dict.fromkeys(names.get(r.removesuffix('.desktop'), r) for r in rows))


def ours(app):
    """Una petición de abrir Dolphin o Konsole con argumentos, dicha con los programas de Ágora. Lo demás pasa igual."""
    args = [str(a) for a in app.get('argv') or []]
    if not args or not on():
        return app
    name = Path(args[0]).name
    if name in ('plasma-systemmonitor', 'ksysguard'):
        return {**app, 'id': WATCH + '.desktop', 'argv': ['/usr/bin/python', str(HERE / 'monitor.py')]}
    if name == 'systemsettings' or name == 'kcmshell6' and len(args) > 1 and args[1] in KCM:
        part = KCM.get(args[1], '') if len(args) > 1 else ''
        return {**app, 'id': TUNE + '.desktop', 'argv': ['/usr/bin/python', str(HERE / 'ajustes.py'), *([part] if part else [])]}
    if name == 'plasma-discover':
        return {**app, 'id': STORE + '.desktop', 'argv': ['/usr/bin/python', str(HERE / 'tienda.py'), *[a for a in args[1:] if a.startswith('appstream:')]]}
    if name == 'spectacle' and '-R' not in args:
        return {**app, 'id': SHOT + '.desktop', 'argv': ['/usr/bin/python', str(HERE / 'capturas.py')]}
    if name == 'dolphin':
        places = [a for a in args[1:] if not a.startswith('--')]
        return {**app, 'id': FILES + '.desktop', 'argv': ['/usr/bin/python', str(HERE / 'archivos.py'), *places], 'any_new': True}
    if name == 'konsole':
        folder, order, k = str(HOME), [], 1
        while k < len(args):
            if args[k] == '-e':
                order = args[k:]
                break
            if args[k] == '--workdir' and k + 1 < len(args):
                folder = args[k + 1]
            k += 2 if args[k] in ('--workdir', '-p', '--profile') else 1
        return {**app, 'id': TERM + '.desktop', 'argv': ['/usr/bin/python', str(HERE / 'terminal.py'), folder, *order], 'any_new': True}
    return app


# ---------- poner y quitar ----------
def said(*args):
    return subprocess.run(args, capture_output=True, text=True, timeout=25).stdout.strip()


def do(*args):
    done = subprocess.run(args, capture_output=True, text=True, timeout=40)
    if done.returncode:
        print('  aviso:', ' '.join(args[:5]), '·', (done.stderr or done.stdout).strip()[:200])
    return done.returncode == 0


def preferred():
    """Lo que ya manda el escritorio para los portales, con los archivos para nosotros y KDE detrás por si acaso."""
    try:
        lines = Path('/usr/share/xdg-desktop-portal/kde-portals.conf').read_text(encoding='utf-8').splitlines()
    except OSError:
        lines = ['[preferred]', 'default=kde']
    ours = {f'org.freedesktop.impl.portal.{n}': who for n, who in (('FileChooser', 'nimbo'), ('AppChooser', 'nimbo'), ('ScreenCast', 'nimbopantalla'))}
    return '\n'.join([x for x in lines if not x.startswith(tuple(ours)) and x.strip()] + [f'{n}={who};kde' for n, who in ours.items()]) + '\n'


def pieces():
    py = '/usr/bin/python ' + str(LIVE)
    entry = '[Desktop Entry]\nType=Application\nName={}\nComment={}\nExec={}\nIcon={}\nCategories={}\nStartupWMClass={}\n{}'
    unit = '[Unit]\nDescription={}\n{}\n[Service]\n{}\n'
    return {
        HOME / f'.local/share/applications/{FILES}.desktop': entry.format('Archivos', 'Tus carpetas, y cómo estaban otros días', f'{py}/archivos.py %U', FILES, 'System;FileTools;FileManager;Qt;', FILES, 'MimeType=inode/directory;\n'),
        HOME / f'.local/share/applications/{TERM}.desktop': entry.format('Terminal', 'La terminal de Ágora', f'{py}/terminal.py', TERM, 'System;TerminalEmulator;GTK;', TERM, 'X-TerminalArgExec=-e\nX-TerminalArgDir=\n'),
        HOME / f'.local/share/applications/{WEB}.desktop': entry.format('Navegador', 'Chromium por dentro, vidrio por fuera', f'{py}/navegador.py %U', WEB, 'Network;WebBrowser;Qt;', WEB, 'MimeType=text/html;x-scheme-handler/http;x-scheme-handler/https;\nActions=privada;\n\n[Desktop Action privada]\nName=Ventana privada\nExec=' + py + '/navegador.py --privada\n'),
        **{HOME / f'.local/share/applications/{app}.desktop': entry.format(name, what, f'{py}/{script}', app, kinds, app, more) for app, name, what, script, kinds, more in (
            (VIEW, 'Visor', 'Fotos, PDF, vídeo, música, documentos y comprimidos', 'visor.py %F', 'Graphics;Viewer;AudioVideo;Qt;', 'MimeType=' + ';'.join([*OPENS[VIEW], *('application/' + x for x in ('msword', 'vnd.ms-excel', 'vnd.openxmlformats-officedocument.spreadsheetml.sheet'))]) + ';\n'),
            (EDIT, 'Editor', 'Texto y código, con todas sus versiones', 'editor.py %F', 'Utility;TextEditor;Qt;', 'MimeType=' + ';'.join(['text/markdown', *OPENS[EDIT]]) + ';\n'),
            (MAIL, 'Correo', 'Tu correo, en cristal', 'correo.py %u', 'Network;Email;Qt;', 'MimeType=x-scheme-handler/mailto;\n'),
            (WATCH, 'Monitor', 'Cada programa, un edificio que crece con lo que gasta', 'monitor.py', 'System;Monitor;Qt;', ''),
            (SHOT, 'Capturas', 'Marcar, tapar datos y anotar', 'capturas.py', 'Graphics;Utility;Qt;', ''),
            (DATES, 'Agenda', 'Tus citas, dichas con palabras', 'agenda.py %F', 'Office;Calendar;Qt;', 'MimeType=text/calendar;\n'),
            (NOTES, 'Notas', 'Apuntar, tachar y dejar a la vista', 'notas.py', 'Office;Utility;Qt;', ''),
            (PEOPLE, 'Contactos', 'Cada persona, con sus correos, citas y notas', 'contactos.py %F', 'Office;ContactManagement;Qt;', 'MimeType=text/vcard;text/x-vcard;\n'),
            (MUSIC, 'Música', 'YouTube, Audius, radios y tus discos en un sitio', 'melodia.py %F', 'AudioVideo;Audio;Player;Qt;', ''),
            (PHOTOS, 'Fotos', 'Tus fotos por días, sitios y personas', 'fotos.py', 'Graphics;Photography;Qt;', ''),
            (TODAY, 'Hoy', 'Buenos días: citas, correos y lo que quedó a medias', 'hoy.py', 'Office;Utility;Qt;', ''),
            (TUNE, 'Ajustes', 'Wifi, sonido, pantallas, bloqueo y todo lo del equipo', 'ajustes.py', 'Settings;Qt;', 'Keywords=configuración;preferencias;opciones;wifi;\n'),
            (SUMS, 'Calculadora', 'Cuentas, porcentajes y unidades', 'calculadora.py', 'Utility;Calculator;Qt;', ''),
            (CLOCK, 'Reloj', 'Alarmas, temporizador, cronómetro y la hora en el mundo', 'reloj.py', 'Utility;Clock;Qt;', ''),
            (KEYS, 'Llaves', 'Tus contraseñas, cifradas y a un toque', 'llaves.py', 'Utility;Security;Qt;', ''),
            (DISKS, 'Discos', 'Memorias, espacio y volver atrás', 'discos.py', 'System;Utility;Qt;', 'Keywords=usb;pendrive;memoria;expulsar;formatear;espacio;\n'),
            (SKY, 'El Tiempo', 'Qué hace, qué hará y si te vas a mojar', 'cielo.py', 'Utility;Qt;', 'Keywords=clima;lluvia;temperatura;\n'),
            (BOARD, 'Pizarra', 'Dibujar y pensar sin límites de papel', 'pizarra.py', 'Graphics;Qt;', 'Keywords=dibujar;paint;esquema;\n'),
            (NEAR, 'Compartir cerca', 'Pasa archivos a otro móvil u ordenador de tu red, sin nube', 'cerca.py %F', 'Network;Utility;Qt;', 'Keywords=localsend;airdrop;enviar;movil;wifi;pasar;\n'),
            (FACES, 'Emojis', 'Emojis y símbolos, buscándolos por su nombre', 'emojis.py', 'Utility;Qt;', 'Keywords=emoticonos;simbolos;caracteres;\n'),
            (STORE, 'Tienda', 'Programas nuevos, ya vestidos de vidrio, y quitar los que sobran', 'tienda.py %U', 'System;PackageManager;Qt;', 'Keywords=instalar;desinstalar;quitar;programas;discover;flatpak;flathub;\nMimeType=' + ';'.join(OPENS[STORE]) + ';\n'),
            (TEXTS, 'Mensajes', 'Los SMS de tu móvil, leídos y contestados desde aquí', 'mensajes.py', 'Network;InstantMessaging;Qt;', 'Keywords=sms;movil;telefono;texto;\n'),
            (TYPE, 'Tipografía', 'Ver una letra nueva e instalarla', 'tipografia.py %F', 'Graphics;Qt;', 'NoDisplay=true\nMimeType=' + ';'.join(OPENS[TYPE]) + ';\n'),
            (PICK, 'Abrir y guardar', 'La ventana de elegir archivos', 'elegir.py', 'Qt;', 'NoDisplay=true\n'),
            (HELLO, 'Bienvenida', 'El paseo de cuando estrenas Ágora', 'bienvenida.py', 'Qt;', 'NoDisplay=true\n'))},
        HOME / '.local/share/xdg-desktop-portal/portals/nimbo.portal': f'[portal]\nDBusName={PORTAL}\nInterfaces=org.freedesktop.impl.portal.FileChooser;org.freedesktop.impl.portal.AppChooser;\nUseIn=KDE\n',
        HOME / '.local/share/xdg-desktop-portal/portals/nimbopantalla.portal': f'[portal]\nDBusName={PORTAL}pantalla\nInterfaces=org.freedesktop.impl.portal.ScreenCast;\nUseIn=KDE\n',
        HOME / f'.local/share/dbus-1/services/{PORTAL}pantalla.service': f'[D-BUS Service]\nName={PORTAL}pantalla\nExec={py}/portal_pantalla.py\n',
        HOME / '.config/xdg-desktop-portal/kde-portals.conf': preferred(),
        HOME / f'.local/share/dbus-1/services/{PORTAL}.service': f'[D-BUS Service]\nName={PORTAL}\nExec={py}/elegir.py\n',
        UNITS / 'nimbo-reloj.service': unit.format('Ágora · suena una alarma', 'ConditionEnvironment=WAYLAND_DISPLAY', f'Type=oneshot\nExecStart={py}/reloj_motor.py suena\nMemoryMax=150M\nTimeoutStartSec=60'),
        UNITS / 'nimbo-novedades.service': unit.format('Ágora · mirar si hay actualizaciones', 'ConditionEnvironment=WAYLAND_DISPLAY', f'Type=oneshot\nExecStart={py}/novedades.py mira\nNice=15\nMemoryMax=250M\nTimeoutStartSec=1800'),
        UNITS / 'nimbo-novedades.timer': '[Unit]\nDescription=Ágora · actualizaciones, una vez a la semana\n[Timer]\nOnCalendar=Sat *-*-* 11:00:00\nPersistent=true\nRandomizedDelaySec=20min\n[Install]\nWantedBy=timers.target\n',
        UNITS / 'nimbo-bienvenida.service': unit.format('Ágora · la bienvenida, la primera vez', f'ConditionPathExists=!{HOME}/.config/nimbo/bienvenida.json\nPartOf=graphical-session.target\nAfter=nimbo-centro.service', "Type=exec\nExecStartPre=/usr/bin/sleep 7\nExecStart=" + py + '/bienvenida.py --orden \'{"primera": true}\'') + '[Install]\nWantedBy=graphical-session.target\n',
        UNITS / 'nimbo-agenda.service': unit.format('Ágora · avisar de las citas', f'ConditionPathExists={HOME}/.local/share/nimbo-agenda', f'Type=oneshot\nExecStart={py}/agenda_motor.py avisa\nNice=15\nMemoryMax=250M\nTimeoutStartSec=90'),
        UNITS / 'nimbo-agenda.timer': '[Unit]\nDescription=Ágora · las citas, cada cinco minutos\n[Timer]\nOnStartupSec=1min\nOnUnitActiveSec=5min\nAccuracySec=10s\n[Install]\nWantedBy=timers.target\n',
        UNITS / 'nimbo-hoy.service': unit.format('Ágora · buenos días, una vez al día', 'ConditionEnvironment=WAYLAND_DISPLAY', f'Type=oneshot\nExecStart={py}/hoy_motor.py alba\nNice=15\nMemoryMax=150M\nTimeoutStartSec=30'),
        UNITS / 'nimbo-hoy.timer': '[Unit]\nDescription=Ágora · ver si empieza el día\n[Timer]\nOnStartupSec=75s\nOnUnitActiveSec=4min\nAccuracySec=20s\n[Install]\nWantedBy=timers.target\n',
        UNITS / 'nimbo-microfono.service': unit.format('Ágora · el micrófono limpio', f'ConditionPathExists={HOME}/.config/nimbo/microfono.conf\nAfter=pipewire.service wireplumber.service\nBindsTo=pipewire.service', f'ExecStart={py}/limpio.py sigue\nRestart=on-failure\nRestartSec=3\nMemoryMax=150M\n[Install]\nWantedBy=pipewire.service'),
        UNITS / 'nimbo-correo.service': unit.format('Ágora · mirar si hay correo nuevo', f'ConditionPathExists={HOME}/.config/nimbo/correo.json', f'Type=oneshot\nExecStart={py}/correo_motor.py mira\nNice=15\nMemoryMax=300M\nTimeoutStartSec=120'),
        UNITS / 'nimbo-correo.timer': '[Unit]\nDescription=Ágora · el correo, cada cinco minutos\n[Timer]\nOnStartupSec=2min\nOnUnitActiveSec=5min\nAccuracySec=30s\n[Install]\nWantedBy=timers.target\n',
        UNITS / 'nimbo-vigila.service': unit.format('Ágora · mirar las webs que vigilas', f'ConditionPathExists={HOME}/.config/nimbo/vigila.json\nConditionEnvironment=WAYLAND_DISPLAY', f'Type=oneshot\nExecStart={py}/navegador.py --vigila\nNice=15\nMemoryMax=1200M\nCPUQuota=80%\nTimeoutStartSec=300'),
        UNITS / 'nimbo-vigila.timer': '[Unit]\nDescription=Ágora · las webs que vigilas, cada hora\n[Timer]\nOnStartupSec=10min\nOnUnitActiveSec=1h\nAccuracySec=5min\n[Install]\nWantedBy=timers.target\n',
        HOME / f'.local/share/dbus-1/services/{FILES}.service': f'[D-BUS Service]\nName={FILES}\nExec={py}/archivos.py --servicio\n',
        HOME / '.local/share/dbus-1/services/org.freedesktop.FileManager1.service': f'[D-BUS Service]\nName=org.freedesktop.FileManager1\nExec={py}/archivos.py --servicio\n',
        UNITS / 'nimbo-gota.service': unit.format('Ágora · la gota: qué hacer con un texto elegido', 'PartOf=graphical-session.target\nAfter=plasma-kwin_wayland.service nimbo-isla.service\nConditionEnvironment=XDG_CURRENT_DESKTOP=KDE', f'Type=dbus\nBusName=org.nimbo.Gota\nExecStart={py}/gota.py\nRestart=on-failure\nRestartSec=5\nEnvironment=GDK_BACKEND=wayland\nMemoryMax=900M') + '[Install]\nWantedBy=graphical-session.target\n',
        UNITS / 'nimbo-dia.service': unit.format('Ágora · tu día en la ciudad cuando no hay nadie', 'PartOf=graphical-session.target\nAfter=plasma-kwin_wayland.service\nConditionEnvironment=XDG_CURRENT_DESKTOP=KDE', f'ExecStart={py}/dia.py vigila\nRestart=on-failure\nRestartSec=20\nMemoryMax=600M\nCPUQuota=80%') + '[Install]\nWantedBy=graphical-session.target\n',
        UNITS / 'nimbo-penumbra.service': unit.format('Ágora · atenuar la pantalla si no hay nadie, y devolverla', 'PartOf=graphical-session.target\nAfter=plasma-kwin_wayland.service plasma-powerdevil.service\nConditionEnvironment=XDG_CURRENT_DESKTOP=KDE', f'ExecStart={py}/penumbra.py vigila\nRestart=always\nRestartSec=10\nMemoryMax=200M') + '[Install]\nWantedBy=graphical-session.target\n',
        UNITS / 'nimbo-marea.service': unit.format('Ágora · recordar cómo está cada carpeta', '', f'Type=oneshot\nExecStart=/usr/bin/python {HOME}/.local/share/taller/nimbo_marea.py\nNice=19\nIOSchedulingClass=idle\nMemoryMax=400M\nTimeoutStartSec=300'),
        UNITS / 'nimbo-marea.timer': '[Unit]\nDescription=Ágora · mirar las carpetas cada diez minutos\n[Timer]\nOnStartupSec=3min\nOnUnitActiveSec=10min\nAccuracySec=1min\n[Install]\nWantedBy=timers.target\n'}


def icons():
    """El icono de cada uno, el mismo que en la barra."""
    import os
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication(['propios'])
    import vitral_ciudad as ciudad
    for name, piece in ((FILES, 'archivos'), (TERM, 'terminal'), (WEB, 'navegador'), (VIEW, 'visor'), (EDIT, 'editor'), (MAIL, 'correo'), (WATCH, 'monitor'), (SHOT, 'capturas'),
                        (DATES, 'agenda'), (NOTES, 'notas'), (PEOPLE, 'contactos'), (MUSIC, 'musica'), (PHOTOS, 'fotos'), (TODAY, 'hoy'), (TUNE, 'ajustes'), (SUMS, 'calculadora'), (CLOCK, 'reloj'), (KEYS, 'llaves'), (DISKS, 'discos'), (STORE, 'tienda'), (SKY, 'tiempo'), (BOARD, 'pizarra'), (FACES, 'emojis'), (NEAR, 'cerca'), (PICK, 'archivos'), (TYPE, 'letras'), (TEXTS, 'mensajes'), (HELLO, 'agora')):
        for side in (48, 128, 256):
            place = HOME / f'.local/share/icons/hicolor/{side}x{side}/apps/{name}.png'
            place.parent.mkdir(parents=True, exist_ok=True)
            ciudad.pixmap(piece, side).save(str(place))
    return app


CONF = (('TerminalApplication', f'/usr/bin/python {LIVE}/terminal.py'), ('TerminalService', TERM + '.desktop'))


def _lists():
    """Lo que está escrito sobre con qué se abre cada cosa. xdg-mime da por roto un lanzador con «Exec = …» y contesta otro."""
    import configparser
    for name in ('kde-mimeapps.list', 'mimeapps.list'):
        conf = configparser.ConfigParser(interpolation=None, strict=False, delimiters=('=',))
        conf.optionxform = str
        try:
            conf.read(HOME / '.config' / name, encoding='utf-8')
            yield conf
        except configparser.Error:
            pass


def written(mime):
    """Con qué se abre, si alguien lo eligió. Vacío: lo decide el sistema."""
    for conf in _lists():
        for app in conf.get('Default Applications', mime, fallback='').split(';'):
            if app.strip():
                return app.strip()
    return ''


def folders():
    return written('inode/directory') or said('xdg-mime', 'query', 'default', 'inode/directory')


def unset(mimes):
    """Quita nuestras líneas y deja que vuelva a decidir el sistema."""
    path, part, out = HOME / '.config/mimeapps.list', '', []
    if not path.is_file():
        return
    for line in path.read_text(encoding='utf-8').splitlines():
        part = line.strip() if line.startswith('[') else part
        if part != '[Default Applications]' or line.split('=')[0].strip() not in mimes:
            out.append(line)
    new = path.with_suffix('.nimbo')
    new.write_text('\n'.join(out) + '\n', encoding='utf-8')
    new.replace(path.resolve())


def take_over(before):
    """Cada programa se queda con lo suyo, una sola vez: lo que tú cambies después se respeta."""
    was = before.setdefault('abre', {})
    for app, mimes in OPENS.items():
        new = [m for m in mimes if m not in was]
        was.update({m: written(m) for m in new})
        if new:
            yield app + '.desktop', new


# Programas de KDE que ya tienen uno de Ágora: siguen instalados y a mano desde la terminal, pero no salen dos veces en el menú.
TWICE = ('org.kde.spectacle', 'org.kde.dolphin', 'org.kde.konsole', 'org.kde.yakuake', 'systemsettings', 'kdesystemsettings', 'org.kde.kinfocenter', 'org.kde.plasma-systemmonitor', 'org.kde.plasma.emojier', 'org.kde.plasma-welcome',
         'org.kde.kmenuedit', 'org.kde.kdeconnect.app', 'org.kde.kdeconnect.nonplasma', 'org.kde.kdeconnect.sms', 'org.kde.drkonqi.coredump.gui',
         'org.kde.discover', 'org.kde.discover.urlhandler', 'org.kde.krfb')      # Krfb sigue detrás: con él la tableta hace de pantalla


def twice(hide):
    for name in TWICE:
        shade(name, hide)
    yaku = HOME / '.config/autostart/yakuake.desktop'    # la terminal que baja es ya la de Ágora
    if yaku.is_file():
        lines = [x for x in yaku.read_text(encoding='utf-8').splitlines() if x.replace(' ', '') != 'Hidden=true']
        if hide:
            lines.insert(lines.index('[Desktop Entry]') + 1, 'Hidden=true')
        yaku.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def shade(name, hide):
    """Fuera de los menús, pero en su sitio: KWin mira el de Spectacle para dejarle hacer la foto que luego usa Ágora."""
    path = HOME / f'.local/share/applications/{name}.desktop'
    whole = Path(f'/usr/share/applications/{name}.desktop')
    if not path.is_file() and not (hide and whole.is_file()):
        return
    lines = [x for x in (path if path.is_file() else whole).read_text(encoding='utf-8').splitlines() if x.replace(' ', '') not in ('NoDisplay=true', 'NoDisplay=false')]      # el de Discover trae un «false» más abajo, y gana el último
    if hide:
        lines.insert(lines.index('[Desktop Entry]') + 1, 'NoDisplay=true')
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def put():
    from nimbo_permisos import _atomic
    if not on():
        lists = HOME / '.config/xdg-terminals.list'
        before = {'carpetas': folders(), 'terminales': lists.read_text() if lists.is_file() else None, 'nuevos': [str(p) for p in pieces() if not p.exists()],
                  'conf': {k: said('kreadconfig6', '--file', 'kdeglobals', '--group', 'General', '--key', k) for k, _ in CONF}}
    else:
        before = json.loads(STATE.read_text())['antes']
        before['nuevos'] = list(dict.fromkeys(before['nuevos'] + [str(p) for p in pieces() if not p.exists()]))      # lo que se añade después también se quita
    for path, text in pieces().items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    twice(True)
    icons()
    turns = list(take_over(before))                      # antes de tocar nada queda escrito cómo estaba
    _atomic(STATE, {'puestos': True, 'antes': before})
    do('update-desktop-database', str(HOME / '.local/share/applications'))
    do('xdg-mime', 'default', FILES + '.desktop', 'inode/directory')
    for app, mimes in turns:
        do('xdg-mime', 'default', app, *mimes)
    for key, value in CONF:
        do('kwriteconfig6', '--file', 'kdeglobals', '--group', 'General', '--key', key, value)
    (HOME / '.config/xdg-terminals.list').write_text(TERM + '.desktop\n')
    do('kbuildsycoca6')
    do('systemctl', '--user', 'daemon-reload')
    do('busctl', '--user', 'call', 'org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'ReloadConfig')
    do('systemctl', '--user', 'enable', '--now', *ENABLED)
    do('systemctl', '--user', 'enable', *LATER)
    do('systemctl', '--user', 'start', '--no-block', 'nimbo-marea.service')


def take():
    """Vuelta atrás. Lo que recuerda la memoria de carpetas se queda, por si vuelves."""
    from nimbo_permisos import _atomic
    if not on():
        return print('No estaban puestos.')
    before = json.loads(STATE.read_text())['antes']
    back, ours_ = {}, {app + '.desktop' for app in OPENS}
    for mime, app in before.pop('abre', {}).items():
        if written(mime) in ours_:                       # si lo cambiaste tú, se queda como lo dejaste
            back.setdefault(app, []).append(mime)
    unset(set(back.pop('', [])))
    for app, mimes in back.items():
        do('xdg-mime', 'default', app, *mimes)
    do('systemctl', '--user', 'disable', '--now', *ENABLED, *LATER)
    if (UNITS / 'nimbo-reloj.timer').is_file():
        do('systemctl', '--user', 'disable', '--now', 'nimbo-reloj.timer')
    for path in pieces():
        if str(path) in before['nuevos']:
            path.unlink(missing_ok=True)
    twice(False)
    if before['carpetas']:
        do('xdg-mime', 'default', before['carpetas'], 'inode/directory')
    for key, value in before['conf'].items():
        do('kwriteconfig6', '--file', 'kdeglobals', '--group', 'General', '--key', key, *([value] if value else ['--delete']))
    lists = HOME / '.config/xdg-terminals.list'
    lists.unlink(missing_ok=True) if before['terminales'] is None else lists.write_text(before['terminales'])
    _atomic(STATE, {'puestos': False, 'antes': before})
    do('update-desktop-database', str(HOME / '.local/share/applications'))
    do('kbuildsycoca6')
    do('systemctl', '--user', 'daemon-reload')
    do('busctl', '--user', 'call', 'org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'ReloadConfig')
    return None


def main():
    sys.path[:0] = [str(HERE), str(HOME / '.local/share/taller')]
    what = sys.argv[1] if len(sys.argv) > 1 else ''
    if what == '--poner':
        put()
    elif what == '--quitar':
        take()
    elif what == '--repetidos':
        twice(True)
        do('kbuildsycoca6')
    elif what != '--estado':
        return print(__doc__)
    print('Puestos' if on() else 'Quitados', '· las carpetas las abre', said('xdg-mime', 'query', 'default', 'inode/directory'))
    return None


if __name__ == '__main__':
    sys.exit(main())
