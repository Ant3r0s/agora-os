"""Emojis y símbolos con sus nombres en español. Los nombres son los que ya trae el escritorio."""
import json
import struct
import unicodedata
import zlib
from pathlib import Path

DICT = Path('/usr/share/plasma/emoji')
KEEP = Path.home() / '.local/state/nimbo/emojis.json'
SIGNS = (('Flechas', '← flecha izquierda|→ flecha derecha|↑ flecha arriba|↓ flecha abajo|↔ flecha doble|↕ flecha vertical|⇐ flecha doble izquierda|⇒ implica|⇔ equivale|↩ volver|↪ seguir|⟳ recargar|➜ flecha gruesa'),
         ('Mates', '± más menos|× por multiplicar|÷ entre dividir|≈ aproximado|≠ distinto|≤ menor o igual|≥ mayor o igual|√ raíz|∞ infinito|∑ suma sumatorio|∏ producto|∫ integral|∂ parcial|π pi|µ micro|° grado|‰ por mil|½ un medio|¼ un cuarto|¾ tres cuartos|² al cuadrado|³ al cubo|¹ uno pequeño|₀ cero abajo|₂ dos abajo|∈ pertenece|∉ no pertenece|⊂ contenido|∪ unión|∩ intersección|∅ vacío|∀ para todo|∃ existe|∴ por tanto'),
         ('Dinero', '€ euro|$ dólar|£ libra|¥ yen|¢ centavo|₿ bitcoin|₽ rublo|₹ rupia|₩ won|₱ peso'),
         ('Escribir', '« comillas abrir|» comillas cerrar|“ comillas inglesas abrir|” comillas inglesas cerrar|‘ comilla simple abrir|’ apóstrofo|— raya|– guion medio|… puntos suspensivos|· punto medio|• viñeta|¿ interrogación abrir|¡ exclamación abrir|ª ordinal femenino|º ordinal masculino|§ sección|¶ párrafo|† cruz nota|‡ doble cruz|№ número|© copyright|® registrado|™ marca|ñ eñe|Ñ eñe mayúscula|ç cedilla|Ç cedilla mayúscula|ü diéresis|ß eszett alemana|æ ae|ø o nórdica|å a nórdica|œ oe'),
         ('Marcas', '✓ bien visto|✔ bien visto grueso|✗ mal equis|✘ mal equis gruesa|★ estrella|☆ estrella vacía|♥ corazón|♦ rombo|♣ trébol|♠ pica|■ cuadrado|□ cuadrado vacío|▲ triángulo|▼ triángulo abajo|● círculo|○ círculo vacío|◆ diamante|☐ casilla|☑ casilla marcada|☎ teléfono|✉ sobre carta|✂ tijeras|♪ nota música|♫ notas música'),
         ('Teclas', '⌘ comando mac|⌥ opción mac|⇧ mayúsculas shift|⌃ control|⏎ intro enter|⌫ borrar|⎋ escape|⇥ tabulador|␣ espacio'),
         ('Griego', 'α alfa|β beta|γ gamma|δ delta|ε épsilon|ζ zeta|η eta|θ theta|λ lambda|μ mi|ξ xi|ρ ro|σ sigma|τ tau|φ fi|χ ji|ψ psi|ω omega|Γ gamma mayúscula|Δ delta mayúscula|Θ theta mayúscula|Λ lambda mayúscula|Σ sigma mayúscula|Φ fi mayúscula|Ψ psi mayúscula|Ω omega ohmio'))


def plain(text):
    return ''.join(c for c in unicodedata.normalize('NFD', text.lower()) if not unicodedata.combining(c))


def read(raw):
    """[(emoji, nombre, grupo, palabras)] del diccionario del escritorio (comprimido por Qt)."""
    data, at = zlib.decompress(raw[4:]), 0

    def number():
        nonlocal at
        at += 4
        return struct.unpack_from('<I', data, at - 4)[0]

    def text():
        nonlocal at
        n = number()
        if at + n > len(data):
            raise ValueError('diccionario roto')
        at += n
        return data[at - n:at].decode()
    out = []
    for _ in range(number()):
        sign, name, group = text(), text(), number()
        out.append((sign, name, group, [text() for _ in range(number())]))
    return out


def emojis():
    for name in ('es', 'en'):
        try:
            return [{'s': s, 'nombre': n, 'grupo': g, 'busca': ' ' + plain(' '.join([n, *words]))} for s, n, g, words in read((DICT / f'{name}.dict').read_bytes())]
        except (OSError, ValueError, struct.error, zlib.error, UnicodeDecodeError):
            continue
    return []


def signs():
    return [{'s': row.split(' ', 1)[0], 'nombre': row.split(' ', 1)[1], 'grupo': group, 'busca': ' ' + plain(row.split(' ', 1)[1] + ' ' + group)} for group, rows in SIGNS for row in rows.split('|')]


def find(rows, words):
    """Primero lo que se llama así, luego lo que tiene que ver."""
    want = plain(words).split()
    if not want:
        return rows
    if len(words.strip()) <= 2 and (same := [r for r in rows if r['s'] == words.strip()]):
        return same
    got = [r for r in rows if all(' ' + w in r['busca'] for w in want)]
    return sorted(got, key=lambda r: (plain(r['nombre']) != ' '.join(want), not all(' ' + w in ' ' + plain(r['nombre']) for w in want), len(r['nombre'])))


def recent():
    try:
        rows = json.loads(KEEP.read_text())
        return [r for r in rows if isinstance(r, str)][:36]
    except (OSError, ValueError, TypeError):
        return []


def used(sign):
    from nimbo_permisos import _atomic
    KEEP.parent.mkdir(parents=True, exist_ok=True)
    rows = [sign, *(r for r in recent() if r != sign)][:36]
    _atomic(KEEP, rows)
    return rows
