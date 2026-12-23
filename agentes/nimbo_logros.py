"""Logros secretos. Se calculan con lo que ya está apuntado; ninguno pide hacer nada peligroso ni gastar tokens."""
import json
import time
from pathlib import Path

import nimbo_foco
import nimbo_horas
import nimbo_juegos as juegos
import nimbo_liga as liga
import nimbo_partida
import nimbo_permisos as files

PATH = Path.home() / '.local/state/nimbo/logros.json'
# clave: (dibujo, nombre, qué hay que hacer, pista mientras es secreto)
ALL = {'pez': ('🐟', 'Primer pez', 'Que alguien pesque algo', 'Junto al borde, con paciencia'), 'bota': ('🥾', 'Zapatero', 'Cinco botas viejas', 'Alguien ha perdido el par. Cinco veces'), 'ballena': ('🐋', 'Existía', 'Ver a la Ballena de la RAM', 'Dicen que es un cuento'),
       'coleccion': ('📖', 'Álbum casi lleno', 'Diez clases de captura distintas', 'No todo lo que se pesca es pescado'), 'apuesta': ('🎟️', 'Ojo clínico', 'Acertar tres Grandes Premios', 'Tres veces a caballo ganador'), 'rico': ('💰', 'Magnate', 'Tener 500 monedas de mentira', 'No sirven para nada, pero cuántas'),
       'gol': ('⚽', 'Pichichi', 'Veinticinco goles en la liga', 'El balón, siempre el balón'), 'chilena': ('🤸', 'De espaldas', 'Diez chilenas', 'Al revés se ve mejor'), 'copa': ('🏆', 'Campeón', 'Una semana de liga terminada', 'El lunes lo sabrás'), 'tuyo': ('🎮', 'Tú también juegas', 'Ganar un partido llevando tú a uno', 'Baja al campo'),
       'casa': ('🏡', 'Propietarios', 'Que levanten la cabaña', 'Un techo se hace poco a poco'), 'bicho': ('🐛', 'Exterminador', 'Resolver tres problemas del PC', 'Tres bichos menos en la ciudad'), 'fuga': ('📱', 'De excursión', 'Que alguien vuelva del móvil', 'Fuera de esta pantalla hay mundo'), 'golpe': ('💫', 'Duelen los huesos', 'Cincuenta caídas', 'La gravedad no perdona'),
       'foco': ('🎯', 'Monje', 'Cuatro ratos de concentración en un día', 'Silencio. Cuatro veces'), 'horas': ('⏱️', 'Autónomo', 'Diez horas apuntadas en un mes', 'El tiempo es oro, si lo apuntas'), 'jugon': ('🕹️', 'Una y me acuesto', 'Cinco horas con tus juegos', 'Solo una más'), 'ovni': ('🛸', 'Encuentro en la tercera fase', 'Ver la abducción', 'Mira al cielo de tus ventanas')}


def _all():
    try:
        data = json.loads(PATH.read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def read():
    return {k: v for k, v in _all().items() if k in ALL}


def mark(name):
    """Para lo que solo se sabe en el momento: el ovni o tu victoria."""
    data = _all()
    if name in ALL and name not in data:
        files._atomic(PATH, {**data, name: time.time()})


def earned():
    j, league = juegos.state(), liga.state()
    fish, table = j['peces'], liga.table(None, league)
    month = nimbo_horas.month()
    done = {'pez': bool(fish), 'bota': fish.get('bota', {}).get('n', 0) >= 5, 'ballena': 'ballena' in fish, 'coleccion': len(fish) >= 10, 'apuesta': sum(1 for r in j['carreras'] if r.get('gana', 0) > r.get('apuesta', 0)) >= 3, 'rico': j['monedas'] >= 500,
            'gol': sum(r['goles'] for r in table) >= 25, 'chilena': sum(r['chilenas'] for r in table) >= 10, 'copa': bool(league['campeones']), 'casa': liga.house()[0] >= 2, 'bicho': j['bichos'] >= 3, 'fuga': j['fugas'] >= 1, 'golpe': sum(j['caidas'].values()) >= 50,
            'foco': max(nimbo_foco.book().values(), default=0) >= 4, 'horas': sum(s for _, s, *_ in month) >= 36000, 'jugon': sum(nimbo_partida.played().values()) >= 300}
    return {k for k, v in done.items() if v}


def check():
    """Apunta los nuevos y devuelve los que aún no se han anunciado."""
    data, now = _all(), time.time()
    got = {**{k: now for k in earned()}, **{k: v for k, v in data.items() if k in ALL}}
    told = [k for k in data.get('dichos', []) if k in ALL]
    new = [k for k in ALL if k in got and k not in told]
    if new or len(got) != len(read()):
        files._atomic(PATH, {**got, 'dichos': told + new})
    return new
