"""Retos: misiones guiadas contra tus propios laboratorios, con pistas que se van soltando.

La idea es que no te quedes mirando una herramienta sin saber qué hacer. Ágora te propone una
misión concreta ("encuentra la inyección SQL en DVWA"), y si te atascas, te da pistas de menos a
más, hasta la solución. Todo contra laboratorios tuyos: nunca sale del alcance.
"""
import json
import urllib.request
from pathlib import Path

import nimbo_permisos as files

STATE = Path.home() / '.local/state/nimbo/retos.json'

# Juice Shop trae su propio marcador con una API real (/api/Challenges/) que dice qué retos están
# resueltos de verdad. Para los que coinciden con los nuestros, los marcamos aquí solos: no hace
# falta pulsar «Hecho» a mano. El texto es el nombre tal cual lo muestra su propio marcador.
JUICE_API = {'juice-scoreboard': 'Score Board', 'juice-admin': 'Login Admin'}

# reto: id, lab, título, dificultad, qué pide, pistas (de menos a más), cómo se resuelve, herramienta sugerida
RETOS = {
    'dvwa': [
        {'id': 'dvwa-sqli', 'titulo': 'Saca la base de datos por SQLi', 'nivel': 'Fácil', 'herramienta': 'sqlmap',
         'pide': 'En DVWA (nivel de seguridad "low"), entra en SQL Injection y consigue listar los usuarios de la base de datos.',
         'pistas': ['El campo "User ID" no filtra lo que escribes.', 'Prueba a escribir 1\' OR \'1\'=\'1 en el campo y envía.',
                    'Para automatizarlo, copia tu cookie PHPSESSID y lánzale sqlmap a la URL del formulario con --cookie.'],
         'solucion': 'sqlmap -u "http://127.0.0.1:8080/vulnerabilities/sqli/?id=1&Submit=Submit" --cookie="PHPSESSID=...; security=low" --dump',
         'flag': 'Cuando veas las contraseñas (hashes) de admin, gordonb, etc., lo has conseguido.'},
        {'id': 'dvwa-brute', 'titulo': 'Rompe el login por fuerza bruta', 'nivel': 'Fácil', 'herramienta': 'hydra',
         'pide': 'En la página Brute Force de DVWA, encuentra la contraseña de admin probando un diccionario.',
         'pistas': ['El formulario manda usuario y contraseña por GET.', 'Fíjate en el texto que sale cuando fallas el login: te sirve para que Hydra sepa que ha fallado.',
                    'Usa el Simulacro de Ágora: elige hydra y la dirección de tu DVWA (127.0.0.1:8080). Ya va armado para esto.'],
         'solucion': 'La demo del Simulacro usa http-get-form con el patrón del formulario y un diccionario corto. admin/password cae enseguida.',
         'flag': 'Cuando Hydra te diga login: admin password: ..., lo tienes.'},
        {'id': 'dvwa-xss', 'titulo': 'Cuela un XSS reflejado', 'nivel': 'Fácil', 'herramienta': '—',
         'pide': 'En XSS (Reflected), consigue que la página ejecute un alert() tuyo.',
         'pistas': ['Lo que escribes en el campo aparece tal cual en la respuesta.', 'Prueba a meter una etiqueta <script>.',
                    'Escribe <script>alert(1)</script> en el campo y envía.'],
         'solucion': '<script>alert(document.cookie)</script> — y verás hasta tu cookie de sesión.',
         'flag': 'Si salta el cuadro de alerta, lo has conseguido.'},
    ],
    'juice-shop': [
        {'id': 'juice-scoreboard', 'titulo': 'Encuentra el marcador escondido', 'nivel': 'Fácil', 'herramienta': '—',
         'pide': 'Juice Shop esconde un panel de retos. Encuéntralo.',
         'pistas': ['Está en una ruta que no enlaza el menú.', 'Prueba rutas típicas de administración o puntuación.',
                    'Entra a /#/score-board.'],
         'solucion': 'La URL del marcador es http://127.0.0.1:3000/#/score-board.',
         'flag': 'Cuando veas la lista de retos con sus estrellas, ya estás dentro.'},
        {'id': 'juice-admin', 'titulo': 'Entra como administrador por SQLi', 'nivel': 'Medio', 'herramienta': '—',
         'pide': 'Salta el login y entra como administrador sin saber su contraseña.',
         'pistas': ['El email del login no está bien filtrado.', 'Una comilla rompe la consulta: email\' --',
                    'Escribe \' or 1=1-- en el email y cualquier cosa en la contraseña.'],
         'solucion': "En el email: ' or 1=1--  — entras como el primer usuario (admin).",
         'flag': 'Si entras sin la contraseña real, reto superado.'},
        {'id': 'juice-dirb', 'titulo': 'Descubre rutas ocultas', 'nivel': 'Medio', 'herramienta': 'gobuster',
         'pide': 'Enumera rutas y ficheros que no están enlazados en Juice Shop.',
         'pistas': ['Un diccionario de rutas comunes descubre un montón.', 'Usa el Simulacro con gobuster contra 127.0.0.1:3000.',
                    'gobuster dir -u http://127.0.0.1:3000 -w un-diccionario — mira ftp/, /rest, /api.'],
         'solucion': 'gobuster dir -u http://127.0.0.1:3000 -w /usr/share/seclists/Discovery/Web-Content/common.txt',
         'flag': 'Cuando encuentres /ftp o /rest/products/search, vas bien.'},
    ],
    'bwapp': [
        {'id': 'bwapp-pick', 'titulo': 'Elige tu fallo', 'nivel': 'Variado', 'herramienta': '—',
         'pide': 'bWAPP tiene más de 100 fallos en un desplegable. Elige uno (empieza por "A1 - Injection") y explótalo.',
         'pistas': ['Entra con bee / bug.', 'El desplegable de arriba cambia el tipo de fallo.',
                    'Empieza por los de dificultad "low" y sube.'],
         'solucion': 'Cada fallo tiene su técnica; usa la chuleta de Ágora para el tipo que elijas.',
         'flag': 'Cada bug resuelto es un reto superado.'},
    ],
    'webgoat': [
        {'id': 'webgoat-lessons', 'titulo': 'Haz las lecciones guiadas', 'nivel': 'Guiado', 'herramienta': '—',
         'pide': 'WebGoat te lleva de la mano. Completa la lección de Inyección SQL.',
         'pistas': ['Regístrate con cualquier usuario y entra.', 'El menú de la izquierda tiene las lecciones por tema.',
                    'Cada lección trae su propio enunciado y comprobación.'],
         'solucion': 'Sigue las instrucciones de cada lección dentro de la propia web.',
         'flag': 'WebGoat te marca en verde cuando aciertas.'},
    ],
    'vapi': [
        {'id': 'vapi-users', 'titulo': 'Audita una API', 'nivel': 'Medio', 'herramienta': '—',
         'pide': 'VAmPI es una API REST vulnerable. Lista usuarios y prueba a saltarte la autorización.',
         'pistas': ['No hay web que mirar: usa curl o Postman.', 'Mira /createUser y /users/v1.',
                    'curl http://127.0.0.1:5001/users/v1 te da la lista; prueba a leer uno que no es tuyo.'],
         'solucion': 'curl http://127.0.0.1:5001/users/v1  y luego /users/v1/{usuario} — fíjate en qué deja ver sin permiso.',
         'flag': 'Si lees datos de un usuario que no eres tú, has encontrado el fallo (BOLA).'},
    ],
}


def _state():
    try:
        data = json.loads(STATE.read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def para_lab(lab_id):
    """Retos de un laboratorio, con su estado (hecho o no)."""
    done = set(_state().get('hechos', []))
    return [{**r, 'hecho': r['id'] in done} for r in RETOS.get(lab_id, [])]


def todos():
    """Todos los retos de todos los labs, con estado."""
    done = set(_state().get('hechos', []))
    out = []
    for lab_id, retos in RETOS.items():
        for r in retos:
            out.append({**r, 'lab': lab_id, 'hecho': r['id'] in done})
    return out


def buscar(reto_id):
    for retos in RETOS.values():
        for r in retos:
            if r['id'] == reto_id:
                return r
    return None


def marcar(reto_id, hecho=True):
    data = _state()
    hechos = set(data.get('hechos', []))
    if hecho:
        hechos.add(reto_id)
    else:
        hechos.discard(reto_id)
    data['hechos'] = sorted(hechos)
    files._atomic(STATE, data)
    return reto_id in hechos


def progreso():
    """(hechos, total)."""
    total = sum(len(v) for v in RETOS.values())
    return len(_state().get('hechos', [])), total


def auto_check(lab_id, base_url, timeout=5):
    """Para laboratorios con marcador propio (hoy, Juice Shop): le pregunta a SU API qué retos tiene
    resueltos de verdad y los marca también aquí, sin que tengas que darle a «Hecho» a mano.

    Devuelve los ids que se acaban de marcar en esta llamada (vacío si no hay nada nuevo, si el
    laboratorio no tiene marcador propio soportado, o si no se pudo consultar)."""
    mapa = JUICE_API if lab_id == 'juice-shop' else {}
    if not mapa:
        return []
    try:
        with urllib.request.urlopen(base_url.rstrip('/') + '/api/Challenges/', timeout=timeout) as r:
            data = json.loads(r.read().decode('utf-8', 'replace'))
    except (OSError, ValueError):
        return []
    items = data.get('data', data) if isinstance(data, dict) else data
    if not isinstance(items, list):
        return []
    resueltos = {it.get('name', '') for it in items if isinstance(it, dict) and it.get('solved')}
    ya = set(_state().get('hechos', []))
    nuevos = [reto_id for reto_id, nombre in mapa.items() if nombre in resueltos and reto_id not in ya]
    for reto_id in nuevos:
        marcar(reto_id, True)
    return nuevos
