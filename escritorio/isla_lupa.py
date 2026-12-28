"""La lupa sin dibujo: de lo que escribes, a dónde te lleva. Sitios de Ágora, programas, ajustes, tus cosas y lo que se puede hacer.

Es un proceso aparte que abre la isla al desplegarse y se va solo al rato: por la entrada le llega {'n', 'texto'} o {'haz'}, por la salida
van las filas. Nada sale de este PC al escribir. Solo pregunta a la IA o busca en la web si eliges esa fila.
"""
import ast
import configparser
import contextlib
import json
import math
import operator
import os
import re
import subprocess
import sys
import threading
import time
import unicodedata
from pathlib import Path

import vitral_marcas

HERE = Path(__file__).resolve().parent
TALLER = Path.home() / '.local/share/taller'
if str(TALLER) not in sys.path:
    sys.path.append(str(TALLER))

ALIASES = {
    'networkmanagement': 'wifi internet conexión red vpn contraseña', 'touchpad': 'trackpad panel táctil portátil gestos',
    'kscreen': 'hdmi monitor resolución escala pantallas orientación', 'pulseaudio': 'altavoces micrófono auriculares volumen sonido salida entrada',
    'access': 'ver leer letra visión accesibilidad', 'powerdevilprofilesconfig': 'batería ahorro suspensión tapa energía',
    'kup': 'backup copia seguridad restaurar', 'autostart': 'inicio arranque automático memoria ram',
    'kded': 'servicios segundo plano memoria ram', 'disks': 'disco ssd almacenamiento salud espacio',
    'screenlocker': 'bloqueo contraseña privacidad', 'keys': 'atajos combinaciones teclado',
    'componentchooser': 'predeterminadas navegador correo', 'updates': 'actualizar actualización software paquetes',
}

# Lo que hay en Ágora: (nombre, cómo lo dirías, orden, icono, color). La orden la entiende «Ir» en Ágora.
PLACES = (
    ('Tu día', 'hoy inicio portada resumen mañana', 'pagina:control', 'dia_tuyo', '#f5b21d'),
    ('Descubre Ágora', 'ayuda tutorial guia manual como funciona aprender instrucciones donde esta empezar atajos', 'descubre:', 'ciudad', '#ff8f6b'),
    ('Conversación con Ágora', 'chat hablar preguntar ia charla', 'pagina:chat', 'claude', '#ff8f6b'),
    ('Hablar con Claude', 'claude opus sonnet anthropic ia chat', 'lamina:claude', 'claude', '#ff8a63'),
    ('Hablar con ChatGPT', 'chatgpt gpt codex openai ia chat', 'lamina:gpt', 'gpt', '#2fd3a0'),
    ('Hablar con la IA de este PC', 'local ollama sin internet privada modelo ia chat', 'lamina:local', 'local', '#7cc043'),
    ('«Contigo»: que la IA vea lo que haces', 'contigo pantalla ver ayuda interactuar ventana ia', 'util:contigo', 'claude', '#ff8f6b'),
    ('Abrir o cerrar la ciudad', 'ciudad bahia edificios barcos ver pantalla completa', 'util:ciudad', 'ciudad', '#7cc4f0'),
    ('La ciudad y sus especialistas', 'ciudad agentes equipo edificios especialistas habitantes vecinos', 'pagina:agents', 'ciudad', '#7cc4f0'),
    ('Quién habla con quién en la ciudad', 'lazos relaciones conexiones puentes agentes', 'lamina:lazos', 'ciudad', '#7cc4f0'),
    ('Encargar un trabajo largo', 'encargos tareas hermes cola pendientes trabajos', 'pagina:advanced/encargos', 'encargos', '#f5b21d'),
    ('Encargos en marcha', 'cola actividad trabajos pendientes progreso', 'pagina:cola', 'encargos', '#f5b21d'),
    ('Tus agentes de fuera', 'forasteros globos claude code codex chatgpt terminal aplicacion agentes sesiones subagentes fuera quien trabaja', 'lamina:forasteros', 'ciudad', '#ff8a63'),
    ('El taller aparte de los agentes', 'taller aparte escritorio invisible agente ia trabajando pantalla virtual mesa parar', 'lamina:obrador', 'ciudad', '#25c0c8'),
    ('Sin internet: traducir, buscar y hablar', 'offline sin red local traductor idioma ingles voz natural lola rafael timbre modelos descargar indice significado', 'lamina:sinred', 'sistema', '#2fd3a0'),
    ('Lo que ha soñado la ciudad', 'suenos sonar luna noche ordenar memoria repetido olvidar contradicciones', 'lamina:suenos', 'memoria', '#a78bfa'),
    ('Cambios por aprobar', 'aduana revisar aprobar permisos cambios archivos ia', 'lamina:aduana', 'encargos', '#f5b21d'),
    ('Permisos y rutinas', 'permisos rutinas trabajo presentacion ahorro automatico', 'pagina:routines', 'encargos', '#f5b21d'),
    ('Telegram', 'telegram bot movil mensajes', 'pagina:advanced/telegram', 'telegram', '#29a3e0'),
    ('Lo que Ágora recuerda de ti', 'memoria recuerda notas preferencias olvidar', 'pagina:mine/notas', 'memoria', '#b78af0'),
    ('Lo que Ágora hace sola', 'tareas automaticas programadas sola rutinas', 'pagina:mine/tareas', 'memoria', '#b78af0'),
    ('Bóveda', 'boveda secretos guardado obsidian', 'pagina:boveda', 'memoria', '#b78af0'),
    ('Historial', 'historial conversaciones anteriores pasado', 'pagina:historial', 'memoria', '#b78af0'),
    ('Recuerdos: todo lo que has visto', 'recuerdos vi lei pantalla historia buscar pasado ayer', 'lamina:recuerdos', 'memoria', '#b78af0'),
    ('Mesas: guardar y montar proyectos', 'mesas ventanas proyecto montar guardar sesion escritorio', 'lamina:mesas', 'bandeja', '#4f7fd6'),
    ('Proyectos', 'proyectos carpetas trabajos', 'lamina:proyecto', 'taller', '#ff8f45'),
    ('Instalar o quitar programas', 'tienda instalar desinstalar quitar descargar programa aplicacion discover flatpak flathub software', 'util:abre:tienda', 'tienda', '#1fbf83'),
    ('Aplicaciones', 'programas apps instaladas todas', 'pagina:apps', 'apps', '#4f7fd6'),
    ('Vista global de los escritorios', 'espacios escritorios ventanas vista abiertas', 'pagina:overview', 'apps', '#4f7fd6'),
    ('Recuperar la última ventana cerrada', 'recuperar cristales cerrada ventana deshacer abrir otra vez', 'util:recoger', 'apps', '#4f7fd6'),
    ('Grabar la pantalla en vídeo', 'grabar video pantalla capturar grabacion tutorial parar', 'util:graba:zona', 'capturas', '#ff5d5d'),
    ('La terminal que baja', 'terminal consola desplegable yakuake orden f12', 'util:baja', 'terminal', '#1fbf83'),
    ('Zonas: poner varias ventanas a la vez', 'zonas repartir ventanas cuatro tres restaurar minimizadas mosaico esquinas columnas dividir pantalla', 'util:zonas', 'apps', '#4f7fd6'),
    ('Seguir donde lo dejé la última vez', 'seguir ayer sesion restaurar abrir ventanas de antes donde lo deje continuar', 'util:seguir', 'apps', '#4f7fd6'),
    ('Ordenar las ventanas', 'juntar traer ventanas ordenar perdidas fuera', 'util:ordena', 'apps', '#4f7fd6'),
    ('El móvil en una ventana', 'movil telefono android pantalla kdeconnect mando', 'lamina:telefono', 'conexiones', '#2fd3a0'),
    ('Mandar al móvil y recibir', 'paloma movil enviar qr archivo telefono compartir', 'lamina:paloma', 'conexiones', '#2fd3a0'),
    ('Taller', 'taller crear herramientas', 'pagina:taller', 'taller', '#ff8f45'),
    ('Duelo de Claude y Codex', 'duelo comparar claude codex gpt', 'pagina:taller/duelo', 'taller', '#ff8f45'),
    ('Convertir archivos', 'convertir formato pdf video imagen audio mp3 mp4 jpg', 'pagina:taller/convertir', 'taller', '#ff8f45'),
    ('Reuniones y actas', 'reuniones actas transcribir grabar', 'pagina:taller/actas', 'taller', '#ff8f45'),
    ('Concentración', 'foco concentracion pomodoro estudiar trabajar silencio', 'pagina:taller/foco', 'taller', '#ff8f45'),
    ('Horas trabajadas', 'horas tiempo trabajado registro', 'pagina:taller/horas', 'taller', '#ff8f45'),
    ('Seguir donde lo dejé', 'seguir continuar deje ultimo', 'pagina:taller/seguir', 'taller', '#ff8f45'),
    ('Gastos', 'gastos dinero facturas suscripciones pagos', 'pagina:taller/gastos', 'taller', '#ff8f45'),
    ('¿Por qué va lento?', 'lento rendimiento memoria ram procesador atasco tarda', 'pagina:taller/lento', 'sistema', '#8a97a0'),
    ('Qué ocupa sitio', 'espacio disco lleno ocupa sitio limpiar pesos', 'pagina:taller/pesos', 'sistema', '#8a97a0'),
    ('Descargas ordenadas', 'descargas ordenar bajado', 'pagina:taller/descargas', 'taller', '#ff8f45'),
    ('Copiado: historial del portapapeles', 'portapapeles copiado pegar copiar historial', 'pagina:taller/copiado', 'taller', '#ff8f45'),
    ('Máquina del tiempo', 'tiempo copia anterior version recuperar archivo borrado restaurar', 'pagina:taller/tiempo', 'taller', '#ff8f45'),
    ('Vigía de webs', 'vigia precio web avisar cambio tienda oferta seguir', 'pagina:taller/vigia', 'taller', '#ff8f45'),
    ('Actualizar el sistema', 'actualizar actualizaciones paquetes sistema', 'pagina:control', 'sistema', '#8a97a0'),
    ('Extras', 'extras sofa habitantes gestos bloqueo opciones activar', 'pagina:extras', 'taller', '#ff8f45'),
    ('Carpetas: color y tamaño', 'carpeta carpetas color colores tamaño pequeño grande iconos escritorio', 'app:org.nimbo.Archivos', 'archivos', '#4f9cf5'),
    ('Habitantes del escritorio', 'habitantes muñecos edificio casa vecinos escritorio quitar poner', 'pagina:extras', 'ciudad', '#ee4f9b'),
    ('Escenas', 'escenas ambiente luces modo', 'pagina:escenas', 'taller', '#ff8f45'),
    ('Juegos', 'juegos jugar partida', 'pagina:juegos', 'juegos', '#ff5d73'),
    ('Fortaleza: seguridad', 'seguridad virus proteger fortaleza defensa ataque legacy', 'pagina:legacy/panel', 'fortaleza', '#4f7fd6'),
    ('Radar de red', 'red radar dispositivos wifi conectados intrusos', 'pagina:redlog', 'fortaleza', '#4f7fd6'),
    ('Qué está usando internet', 'internet red consumo conexion programas trafico', 'lamina:red', 'fortaleza', '#4f7fd6'),
    ('Cuentas y conexiones', 'cuentas conexiones iniciar sesion claude chatgpt google', 'pagina:settings', 'conexiones', '#2fd3a0'),
    ('Motor: qué IA contesta', 'motor modelo proveedor ia cambiar', 'pagina:models', 'conexiones', '#2fd3a0'),
    ('Modo reserva', 'reserva limite sin conexion agotado local', 'lamina:reserva', 'conexiones', '#2fd3a0'),
    ('Estado del PC y mandos', 'sistema bateria sonido brillo temperatura memoria control mandos', 'pagina:system', 'sistema', '#8a97a0'),
    ('Ajustes', 'ajustes configuracion opciones preferencias control equipo', 'ajustes:red', 'ajustes', '#25c0c8'),
    ('Wifi y red', 'wifi internet conexion red router contraseña conectar', 'ajustes:red', 'web', '#25c0c8'),
    ('Sonido: altavoz y micrófono', 'sonido volumen altavoz microfono audio salida entrada', 'ajustes:sonido', 'musica', '#ee4f9b'),
    ('Pantallas: tamaño, letra y brillo', 'pantalla monitor resolucion escala brillo hdmi girar luz nocturna', 'ajustes:pantallas', 'visor', '#ff8f6b'),
    ('El móvil o la tableta como otra pantalla', 'tableta tablet ipad movil segunda tercera pantalla extender monitor', 'ajustes:pantallas', 'visor', '#1fbf83'),
    ('Energía y batería', 'energia bateria ahorro rendimiento apagar', 'ajustes:energia', 'sistema', '#7cc043'),
    ('Bloqueo y seguridad del equipo', 'bloqueo automatico contraseña seguridad cortafuegos', 'ajustes:bloqueo', 'fortaleza', '#4f7fd6'),
    ('Con qué programa se abre cada cosa', 'predeterminado abrir programa navegador correo arranque inicio', 'ajustes:programas', 'apps', '#9b6be0'),
    ('Impresoras y escáner', 'impresora imprimir escaner escanear papel', 'ajustes:imprimir', 'archivos', '#2f7de0'),
    ('Ver y manejar mejor: accesibilidad', 'accesibilidad cursor grande teclado pantalla lector lupa ampliar movimiento', 'ajustes:facil', 'hoy', '#f5b21d'),
    ('Este equipo', 'version memoria disco procesador informacion equipo', 'ajustes:equipo', 'monitor', '#7cc4f0'),
    ('Todos los ajustes', 'kde avanzado sistema todos', 'pagina:settings_catalogue', 'sistema', '#8a97a0'),
    ('Bluetooth', 'bluetooth auriculares raton cascos emparejar', 'lamina:bluetooth', 'conexiones', '#5a8df0'),
    ('Hacer sonar el móvil', 'encontrar buscar perdido donde esta mi movil telefono llamar sonar', 'util:movil', 'conexiones', '#1fbf83'),
    ('Compartir la wifi con un código', 'wifi qr codigo contraseña invitados compartir visita', 'ajustes:red', 'web', '#25c0c8'),
    ('Micrófono sin ruido ni eco', 'microfono limpio ruido eco cancelar llamada reunion videollamada', 'ajustes:sonido', 'musica', '#ee4f9b'),
    ('Gestos del panel táctil', 'gestos panel tactil touchpad tres dedos', 'ajustes:aparatos', 'conexiones', '#5a8df0'),
    ('Cámara', 'camara webcam', 'lamina:camara', 'conexiones', '#1fbf83'),
    ('Gestos con la mano: encender o apagar', 'gestos camara mano webcam', 'util:gestos', 'conexiones', '#1fbf83'),
    ('Modo cine: encender o apagar', 'cine pelicula video oscurecer otra pantalla netflix youtube', 'util:cine', 'sistema', '#9b6be0'),
    ('Todos los avisos', 'avisos notificaciones historial', 'pagina:notifications', 'sistema', '#8a97a0'),
    ('El tiempo que hace', 'clima tiempo lluvia temperatura hace mañana', 'pagina:clima', 'dia', '#f5b21d'),
    ('Ayuda de los habitantes: encender o apagar', 'habitantes ayudar ofrecer programas ventanas vecinos asistente', 'util:ayudantes', 'ciudad', '#ee4f9b'),
    ('Subtítulos de lo que suena: poner o quitar', 'subtitulos transcribir voz video pelicula sordo leer directo audio', 'util:subtitulos', 'capturas', '#5a8df0'),
    ('Traducir algo de la pantalla', 'traducir idioma ingles encima rodear pantalla lupa', 'util:lupa', 'capturas', '#25c0c8'),
    ('Capturar la pantalla', 'captura pantallazo foto pantalla recorte', 'util:captura', 'capturas', '#25c0c8'),
    ('Rodear algo y preguntar qué es', 'rodear que es pantalla reconocer buscar lupa circulo', 'util:lupa', 'capturas', '#25c0c8'),
    ('Clavar un trozo de pantalla', 'clavar fijar encima trozo pantalla', 'util:clavar', 'capturas', '#25c0c8'),
    ('Dibujar en la pantalla', 'dibujar flecha lapiz señalar pintar', 'util:dibujar', 'capturas', '#25c0c8'),
    ('Coger un color de la pantalla', 'color cuentagotas hexadecimal', 'util:color', 'capturas', '#25c0c8'),
    ('Copiar texto de la pantalla', 'copiar texto imagen ocr leer', 'util:copiar', 'capturas', '#25c0c8'),
    ('La bandeja del borde', 'bandeja dejar guardar archivos borde', 'util:bandeja', 'bandeja', '#9b6be0'),
    ('Colores de Ágora', 'colores tema paleta aspecto vidrio', 'lamina:colores', 'sistema', '#ee4f9b'),
    ('Modo claro u oscuro, y el fondo', 'oscuro claro noche tema fondo ciudad bahia paisaje', 'ajustes:aspecto', 'sistema', '#ee4f9b'),
    ('Bloquear el PC', 'bloquear pantalla salir', 'util:bloquear', 'sistema', '#8a97a0'),
    ('Apagar, reiniciar o suspender', 'apagar reiniciar suspender cerrar sesion dormir', 'util:apagar', 'sistema', '#ee4438'),
    ('Silenciar el sonido', 'silencio mudo callar volumen', 'util:silencio', 'sistema', '#8a97a0'),
)
OWN = {'Agenda': 'calendario citas eventos cumpleaños quedar reunion', 'Notas': 'apuntes lista escribir post-it pendientes', 'Contactos': 'personas gente telefonos amigos agenda telefonica', 'Musica': 'musica canciones escuchar spotify youtube radio letra', 'Fotos': 'imagenes galeria recuerdos google photos album',
       'Correo': 'mail email gmail mensajes bandeja', 'Navegador': 'internet web chrome youtube marcadores', 'Archivos': 'carpetas documentos dolphin descargas ficheros', 'Terminal': 'consola konsole comandos', 'Editor': 'codigo texto programar', 'Visor': 'pdf imagen video ver abrir',
       'Monitor': 'procesos rendimiento memoria tareas cerrar programa lento', 'Capturas': 'pantallazo grabar pantalla recorte', 'Hoy': 'buenos dias resumen mañana', 'Calculadora': 'cuentas sumar porcentaje convertir unidades',
       'Tienda': 'instalar programas desinstalar quitar discover descargar aplicacion',
       'Reloj': 'alarma temporizador cronometro despertador cuenta atras hora mundo', 'Llaves': 'contraseñas claves codigos dos pasos gestor', 'Ajustes': 'configuracion opciones preferencias', 'Discos': 'usb pendrive memoria expulsar sacar formatear espacio restaurar volver atras punto restauracion snapshot', 'Tiempo': 'clima lluvia temperatura prevision llovera calor frio paraguas',
       'Mensajes': 'sms movil telefono texto escribir contestar', 'Pizarra': 'dibujar paint esquema garabato pintar diagrama', 'Compartir cerca': 'localsend airdrop pasar enviar mandar archivos movil android iphone wifi ordenador', 'Emojis': 'emoticonos simbolos caritas flechas caracteres especiales'}
KIND_NAMES = {'persona': 'Persona', 'cita': 'Cita', 'nota': 'Nota', 'correo': 'Correo', 'foto': 'Foto', 'cancion': 'Música', 'archivo': 'Archivo', 'web': 'Web', 'charla': 'Conversación'}
KIND_LOOK = {'persona': ('contactos', '#ee4f9b'), 'cita': ('agenda', '#ee4438'), 'nota': ('notas', '#f5b21d'), 'correo': ('correo', '#4f9cf5'), 'foto': ('fotos', '#1fbf83'), 'cancion': ('musica', '#9b6be0'), 'archivo': ('archivos', '#4f9cf5'),
             'web': ('navegador', '#25c0c8'), 'charla': ('claude', '#ff8f6b')}
EMPTY = ('Descubre Ágora', 'Tu día', 'Recuerdos: todo lo que has visto', 'Capturar la pantalla', 'Mesas: guardar y montar proyectos')
FILLER = set('a al de del la el los las un una unos unas y o en con por para que me mi mis lo se es esta estan como donde quiero quisiera puedo abre abrir abreme ve ir llevame ponme busca buscar encuentra encontrar ensename muestrame hay ver no va funciona tengo problema'.split())


SVGS = Path.home() / '.cache/nimbo-isla/iconos'


class _Drawn:
    def __contains__(self, name):
        return (SVGS / (name + '.svg')).is_file()


def glass(app):
    """La pieza de vidrio de un programa, si la tiene dibujada y ya está en SVG."""
    name = vitral_marcas.known(app or '', _Drawn())
    return name if name and name in _Drawn() else ''


def draw_icons():
    """Los iconos de vidrio de Ágora, en SVG, para que la isla los pinte sin cargar Qt. Solo si han cambiado."""
    source, mark = HERE / 'vitral_ciudad.py', SVGS / '.hecho'
    stamp = f"{source.stat().st_mtime_ns} {(HERE / 'vitral_marcas.py').stat().st_mtime_ns}"
    with contextlib.suppress(OSError):
        if mark.read_text() == stamp:
            return
    SVGS.mkdir(parents=True, exist_ok=True)
    code = 'import sys; from pathlib import Path; import vitral_ciudad as v\nfor k in v.ICONS: (Path(sys.argv[1]) / (k + ".svg")).write_text(v.svg(k))'
    subprocess.run([sys.executable, '-c', code, str(SVGS)], cwd=HERE, timeout=30, check=True, env={**os.environ, 'QT_QPA_PLATFORM': 'offscreen'})
    mark.write_text(stamp)


def norm(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', str(text).casefold()) if not unicodedata.combining(c))


def words_of(text):
    rows = re.findall(r'\w+', norm(text))
    return [w for w in rows if w not in FILLER] or rows


def near(a, b):
    """Una letra de más, de menos, cambiada o bailada. Para «calendaro» o «agneda»."""
    if abs(len(a) - len(b)) > 1:
        return False
    k = 0
    while k < min(len(a), len(b)) and a[k] == b[k]:
        k += 1
    return a[k + 1:] == b[k + 1:] or a[k + 1:] == b[k:] or a[k:] == b[k + 1:] or (a[k:k + 2] == b[k:k + 2][::-1] and a[k + 2:] == b[k + 2:])


def score(want, name, more='', loose=False):
    """Cuánto se parece: todas las palabras tienen que estar (o la mitad, si va suelto); en el nombre vale más, y empezar por ahí, más."""
    hits = 0
    first, rest, total = re.findall(r'\w+', norm(name)), re.findall(r'\w+', norm(more)), 0
    for w in want:
        best = max([12 if w == n else 9 if n.startswith(w) else 4 if len(w) > 3 and w in n else 3 if len(w) > 4 and near(w, n) else 0 for n in first]
                   + [7 if w == n else 5 if n.startswith(w) else 2 if len(w) > 4 and near(w, n) else 0 for n in rest] + [0])
        if not best and not loose:
            return 0
        hits += bool(best)
        total += best
    if not hits or hits * 2 < len(want):
        return 0
    return total / len(want) + (4 if first and norm(name).startswith(' '.join(want)) else 0) - len(first) * .1


def calculate(expression):
    ops = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Mod: operator.mod, ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos}

    def visit(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            out = node.value
        elif isinstance(node, ast.BinOp) and type(node.op) in ops:
            a, b = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Pow) and (abs(b) > 12 or abs(a) > 1e8):
                raise ValueError
            out = ops[type(node.op)](a, b)
        elif isinstance(node, ast.UnaryOp) and type(node.op) in ops:
            out = ops[type(node.op)](visit(node.operand))
        else:
            raise ValueError
        if isinstance(out, complex) or abs(out) > 1e60:
            raise ValueError
        return out
    text = re.sub(r'(?<=\d),(?=\d)', '.', expression.strip().lstrip('=').strip()).replace('×', '*').replace('x', '*').replace('÷', '/').replace('^', '**')
    text = re.sub(r'(\d+(?:\.\d+)?)\s*%\s*de\s*', r'\1/100*', text)
    if len(text) > 120 or not re.search(r'\d', text) or not re.search(r'[-+*/%(]', text):
        return None
    try:
        out = visit(ast.parse(text, mode='eval').body)
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError, RecursionError, MemoryError):
        return None
    return str(out) if isinstance(out, int) else (str(int(out)) if math.isfinite(out) and out == int(out) and abs(out) < 1e15 else f'{out:.10g}').replace('.', ',')


def row(title, detail, do, icon='apps', color='#4f7fd6', **more):
    return {'titulo': str(title)[:140], 'detalle': str(detail)[:200], 'haz': do, 'icono': icon, 'color': color, **more}


def doings(text):
    """Lo que se entiende como una orden: apuntar, quedar, poner música, escribir, calcular…"""
    out, clean = [], text.strip()
    low = norm(clean)
    if len(low) != len(clean):                           # con acentos sueltos no se puede recortar por el mismo sitio
        clean = unicodedata.normalize('NFC', clean)
        low = norm(clean)
    got = calculate(clean)
    if got is not None:
        out.append(row('= ' + got, 'Copiar el resultado', {'copia': got}, 'apps', '#7cc043', seguro=True))
    with contextlib.suppress(Exception):
        import reloj_motor
        if ring := reloj_motor.understand(clean):
            out.append(row(reloj_motor.told(ring), 'Ponerlo en el Reloj', {'orden': ['reloj.py', ring]}, 'reloj', '#f5a524', seguro=True))
            return out
    m = re.match(r'(?:apunta|anota|nota|apuntame)[: ]+(.{2,})', low)
    if m:
        rest = clean[m.start(1):]
        out.append(row('Apuntar: ' + rest, 'Se guarda en Notas', {'nota': rest}, 'notas', '#f5b21d', seguro=True))
    m = re.match(r'(?:recuerdame|recordatorio|cita|quedada|quedar|evento|agenda|reunion)[: ]+(.{3,})', low)
    phrase = clean[m.start(1):] if m else clean
    dated = re.search(r'\b(hoy|manana|pasado|lunes|martes|miercoles|jueves|viernes|sabado|domingo|a las? \d|\d{1,2}:\d\d|el \d{1,2}|dentro de)\b', low)
    if (m or dated) and len(low.split()) > 1:
        with contextlib.suppress(Exception):
            import agenda_motor
            r = agenda_motor.understand(phrase)
            if r and r.get('titulo'):
                from datetime import datetime
                start = datetime.fromisoformat(r['inicio'])
                when = agenda_motor.said_day(start) + ('' if r['todo'] else f', {start:%H:%M}')
                out.append(row('Apuntar en la Agenda: ' + r['titulo'], when, {'orden': ['agenda.py', {'nueva': {'frase': phrase}}]}, 'agenda', '#ee4438', seguro=bool(m)))
    m = re.match(r'(?:pon|ponme|escuchar|reproduce|musica)(?: musica)?(?: de)? (.{2,})', low)
    if m:
        rest = clean[m.start(1):]
        out.append(row('Poner ' + rest, 'En Música', {'orden': ['melodia.py', {'pon': rest}]}, 'musica', '#9b6be0', seguro=True))
    m = re.match(r'(pausa|para la musica|sigue|siguiente|anterior)(?: cancion)?$', low)
    if m:
        out.append(row({'pausa': 'Pausar', 'para la musica': 'Pausar', 'sigue': 'Seguir', 'siguiente': 'Siguiente canción', 'anterior': 'Canción anterior'}[m[1]], 'Lo que esté sonando', {'suena': {'siguiente': 'next', 'anterior': 'previous', 'sigue': 'play'}.get(m[1], 'pause')}, 'musica', '#9b6be0', seguro=True))
    m = re.match(r'(?:correo|escribe|escribir|mail|email|escribele)(?: un correo)?(?: a)? (.{2,})', low)
    if m:
        rest = clean[m.start(1):]
        with contextlib.suppress(Exception):
            import contactos_motor
            for p in [p for p in contactos_motor.everyone(rest) if p['correos']][:2]:
                out.append(row('Escribir a ' + p['nombre'], p['correos'][0], {'orden': ['correo.py', {'escribe': {'para': p['correos'][0]}}]}, 'correo', '#4f9cf5', seguro=True))
        if re.fullmatch(r'[^\s@]+@[^\s@]+\.\w+', rest):
            out.append(row('Escribir a ' + rest, 'Correo nuevo', {'orden': ['correo.py', {'escribe': {'para': rest}}]}, 'correo', '#4f9cf5', seguro=True))
    m = re.match(r'(volumen|sonido|brillo)(?: al?)? ?(\d{1,3}) ?%?$', low)
    if m:
        value = min(100, int(m[2]))
        what = 'brillo' if m[1] == 'brillo' else 'volumen'
        out.append(row(f'{what.capitalize()} al {value} %', 'Ahora mismo', {what: max(3, value) if what == 'brillo' else value}, 'sistema', '#8a97a0', seguro=True))
    m = re.match(r'escritorio ([1-4])$|espacio ([1-4])$', low)
    if m:
        out.append(row(f'Ir al escritorio {m[1] or m[2]}', 'En esta pantalla', {'ir': 'espacio:' + (m[1] or m[2])}, 'apps', '#4f7fd6', seguro=True))
    if re.fullmatch(r'(https?://)?([\w-]+\.)+[a-z]{2,}(/\S*)?', clean) and '@' not in clean and not Path(clean).exists():
        out.append(row('Abrir ' + clean, 'En el Navegador', {'web': clean if '//' in clean else 'https://' + clean}, 'navegador', '#25c0c8', seguro=True))
    return out


class Lupa:
    def __init__(self):
        self.apps_, self.kcm_, self.windows, self.desks = None, None, [], []

    def apps(self):
        if self.apps_ is None:
            with contextlib.suppress(OSError, ValueError, subprocess.SubprocessError):
                self.apps_ = json.loads(subprocess.check_output([sys.executable, str(TALLER / 'catalog.py')], timeout=8))
        return self.apps_ or []

    def settings(self):
        """Los ajustes de Plasma, con el nombre y las palabras que ellos mismos traen."""
        if self.kcm_ is None:
            rows = []
            import propios
            for path in Path('/usr/share/applications').glob('kcm_*.desktop'):
                if path.stem in propios.GONE:
                    continue
                p = configparser.ConfigParser(interpolation=None, strict=False)
                with contextlib.suppress(OSError, configparser.Error, KeyError, UnicodeDecodeError):
                    p.read(path, encoding='utf-8')
                    e, key = p['Desktop Entry'], path.stem
                    rows.append((e.get('Name[es]') or e['Name'], (e.get('Comment[es]') or e.get('Comment') or ''), key, ALIASES.get(key.removeprefix('kcm_'), '') + ' ' + (e.get('X-KDE-Keywords[es]') or '')))
            self.kcm_ = rows
        return self.kcm_

    def start(self):
        """Con la caja vacía: por dónde empezar."""
        with contextlib.suppress(Exception):
            from datetime import datetime, timedelta

            import agenda_motor
            now = datetime.now()
            soon = [r for r in agenda_motor.between(now, now + timedelta(hours=14)) if r['de'] > now and not r['todo']][:1]
            if soon:
                r = soon[0]
                yield row(r['titulo'], f"{agenda_motor.said_day(r['de'])}, {r['de']:%H:%M}", {'abre': ['cita', r['uid']]}, *KIND_LOOK['cita'], grupo='Lo siguiente')
        for p in PLACES:
            if p[0] in EMPTY:
                yield row(p[0], '', {'ir': p[2]}, p[3], p[4], grupo='Sugerencias')

    def quick(self, text):
        """Lo que se sabe al momento: órdenes, sitios de Ágora, programas y ajustes."""
        want = words_of(text)
        if not want:
            return []
        out = self.known(want)
        sure = doings(text)
        if not out and len(want) > 1 and not any(r.get('seguro') for r in sure):
            out = self.known(want, True)[:4]
        out += [{**r, 'grupo': 'Hacer', 'peso': 40 if r.pop('seguro', False) else 11.5} for r in sure]
        out.sort(key=lambda r: -r['peso'])
        kept, count = [], {}
        for r in out:
            count[r['grupo']] = count.get(r['grupo'], 0) + 1
            if count[r['grupo']] <= 4:
                kept.append(r)
        best = {}
        for r in kept:
            best.setdefault(r['grupo'], len(best))           # cada grupo junto, el que más se parece primero
        return sorted(kept[:9], key=lambda r: best[r['grupo']])

    def known(self, want, loose=False):
        out = []
        for name, more, do, icon, color in PLACES:
            if s := score(want, name, more, loose):
                out.append(row(name, 'En Ágora', {'ir': do}, icon, color, grupo='En Ágora', peso=s + .5))
        for a in self.apps():
            if s := score(want, a['name'], a['description'] + ' ' + (OWN.get(a['id'].split('.')[2], '') if a['id'].startswith('org.nimbo.') else ''), loose):
                own = a['id'].startswith('org.nimbo.')
                out.append(row(a['name'], a['description'] or 'Programa', {'app': a['id']}, glass(a['id']), '#4f7fd6', imagen='' if glass(a['id']) else a['icon'], grupo='Programas', peso=s + (3 if own else 1)))
        for name, detail, key, more in self.settings():
            if s := score(want, name, detail + ' ' + more, loose):
                out.append(row(name, detail or 'Ajuste del sistema', {'ir': 'ajuste:' + key}, 'sistema', '#8a97a0', grupo='Ajustes', peso=s - .5))
        for w in self.windows:
            if s := score(want, w['titulo'], w['app'], loose):
                out.append(row(w['titulo'], 'Ventana abierta', {'ventana': w['clave']}, 'apps', '#4f7fd6', grupo='Abierto ahora', peso=s + 2))
        for m in self.desks:
            if s := score(want, m['nombre'], 'mesa', loose):
                out.append(row('Montar la mesa ' + m['nombre'], 'Sus ventanas, como las dejaste', {'ir': 'mesa:' + m['id']}, 'apps', '#4f7fd6', grupo='En Ágora', peso=s + 1))
        return sorted(out, key=lambda r: -r['peso'])

    def around(self):
        """Lo que cambia de una vez a otra: las ventanas abiertas y tus mesas."""
        with contextlib.suppress(Exception):
            got = subprocess.run(['qdbus6', 'org.nimbo.Centro', '/Centro', 'org.nimbo.Centro.Ventanas'], capture_output=True, text=True, timeout=3, check=True).stdout
            self.windows = [{'clave': str(w['clave']), 'titulo': str(w['titulo']), 'app': str(w['app'])} for w in json.loads(got)]
        with contextlib.suppress(Exception):
            import nimbo_mesas
            self.desks = [{'id': str(m['id']), 'nombre': str(m['nombre'])} for m in nimbo_mesas.load()]

    @staticmethod
    def asks(text):
        return [row('Preguntar a Ágora', text, {'ir': 'pregunta:' + text}, 'claude', '#ff8f6b', grupo='Si no está aquí'),
                row('Buscar en la web', text, {'busca': text}, 'navegador', '#25c0c8', grupo='Si no está aquí')]

    @staticmethod
    def own(kind, text):
        """Tus cosas: correos, notas, fotos… Se buscan con las palabras, sin «busca» ni «dónde está»."""
        import buscador_motor
        want = ' '.join(w for w in re.findall(r'\S+', text) if norm(w.strip('¿?¡!.,:')) not in FILLER) or text
        icon, color = KIND_LOOK[kind]
        return [row(r['titulo'], KIND_NAMES[kind] + (' · ' + r['detalle'] if r['detalle'] else ''), {'abre': [kind, r['ref']]}, icon, color, grupo='Tus cosas', peso=score(words_of(want), r['titulo']) + (r.get('at') or 0) / 1e10) for r in buscador_motor.search(kind, want, 3)
                if kind != 'web' or score(words_of(want), r['titulo'], r['ref'])]


    @staticmethod
    def vague(text):
        """¿Lo cuentas como lo recuerdas? Al menos dos palabras con contenido."""
        return len([w for w in re.findall(r'\w{3,}', text) if norm(w) not in FILLER]) >= 2

    @staticmethod
    def near(text):
        """Lo que habla de eso aunque no lleve esas palabras."""
        import sentido
        return [row(r['titulo'], KIND_NAMES[r['clase']] + ' · ' + r['detalle'], {'abre': [r['clase'], r['ref']]}, *KIND_LOOK[r['clase']], grupo='Habla de eso') for r in sentido.search(text)]


# ---------- hacer ----------
def _centro(method, *args):
    subprocess.run(['qdbus6', 'org.nimbo.Centro', '/Centro', 'org.nimbo.Centro.' + method, *args], timeout=8, check=True, capture_output=True)


def do(what):
    """Devuelve lo que hay que decir, o nada si ya se ve."""
    import lazos
    (kind, value), = what.items()
    if kind == 'ir':
        _centro('Ir', value)
    elif kind == 'app':
        _centro('Launch', value)
    elif kind == 'ventana':
        _centro('Select', value)
    elif kind == 'abre':
        lazos.abre(*value)
    elif kind == 'orden':
        lazos.orden(*value)
    elif kind == 'web':
        lazos.abre('web', value)
    elif kind == 'busca':
        from urllib.parse import quote_plus

        import navegador_motor
        lazos.abre('web', navegador_motor.SEARCH[navegador_motor.settings()['buscador']][1] + quote_plus(value))
    elif kind == 'copia':
        subprocess.run(['wl-copy', '--', value], timeout=4, check=True)
        return f'Copiado: {value}'
    elif kind == 'nota':
        import notas_motor
        first, _, rest = value.partition('\n')
        notas_motor.save({'id': '', 'titulo': first[:80], 'texto': (value if len(first) > 80 else rest).strip()})
        return 'Apuntado en Notas.'
    elif kind == 'suena':
        subprocess.run(['playerctl', value], timeout=4, check=False, capture_output=True)
    elif kind == 'volumen':
        subprocess.run(['wpctl', 'set-volume', '@DEFAULT_AUDIO_SINK@', f'{int(value) / 100:.2f}'], timeout=4, check=True)
    elif kind == 'brillo':
        subprocess.run(['brightnessctl', 'set', f'{int(value)}%'], timeout=4, check=True, capture_output=True)
    return ''


def serve():
    lupa, now, out = Lupa(), [0], threading.Lock()

    def tell(**what):
        with out:
            print(json.dumps(what, ensure_ascii=False), flush=True)

    def look(n, text):
        from concurrent.futures import ThreadPoolExecutor, as_completed
        if not text.strip():
            return tell(n=n, filas=list(lupa.start()), fin=True)
        quick = lupa.quick(text)
        tell(n=n, filas=quick + lupa.asks(text), fin=False)
        time.sleep(.12)                                  # si sigues escribiendo, esta búsqueda ya no hace falta
        if now[0] != n or len(text.strip()) < 2 or calculate(text) is not None:
            return tell(n=n, filas=quick + lupa.asks(text), fin=True)
        mine = []
        with ThreadPoolExecutor(4) as pool:
            for job in as_completed([pool.submit(lambda k=k: lupa.own(k, text) if now[0] == n else []) for k in KIND_NAMES]):
                if now[0] != n:
                    return None
                rows = job.result()
                if rows:
                    mine = list({(r['titulo'], r['haz']['abre'][0]): r for r in sorted(mine + rows, key=lambda r: r['peso'])}.values())[::-1]
                    notes = {r['titulo'] for r in mine if r['haz']['abre'][0] == 'nota'}
                    mine = [r for r in mine if r['haz']['abre'][0] != 'archivo' or r['titulo'].removesuffix('.md') not in notes]
                    tell(n=n, filas=quick + mine[:8] + lupa.asks(text), fin=False)
        near = []
        if lupa.vague(text) and now[0] == n:
            tell(n=n, filas=quick + mine[:8] + lupa.asks(text), fin=False)
            time.sleep(.25)                              # lo caro, cuando ya has parado de escribir
            if now[0] != n:
                return None
            have = {tuple(r['haz']['abre']) for r in mine}
            near = [r for r in lupa.near(text) if tuple(r['haz']['abre']) not in have][:4]
        return tell(n=n, filas=quick + mine[:8] + near + lupa.asks(text), fin=True)

    def act(what):
        try:
            tell(hecho=do(what))
        except Exception as error:
            print('lupa', type(error).__name__, error, file=sys.stderr, flush=True)
            tell(fallo='Eso no se ha podido abrir. Prueba otra vez.')
    threading.Thread(target=lambda: (lupa.around(), lupa.apps(), lupa.settings()), daemon=True).start()
    for line in sys.stdin:
        with contextlib.suppress(ValueError, KeyError, TypeError):
            what = json.loads(line)
            if 'haz' in what:
                threading.Thread(target=act, args=(what['haz'],)).start()
            else:
                now[0] = what['n']
                threading.Thread(target=look, args=(what['n'], str(what['texto'])[:300]), daemon=True).start()


if __name__ == '__main__':
    if len(sys.argv) > 1:
        L = Lupa()
        text = ' '.join(sys.argv[1:])
        for r in L.quick(text) + [r for k in KIND_NAMES for r in L.own(k, text)]:
            print(f"{r['peso']:5.1f} {r['grupo']:10} {r['titulo']}  [{r['detalle'][:50]}]")
    else:
        serve()
