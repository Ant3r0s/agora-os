"""Las cuentas de la Calculadora, sin ventanas: expresiones, porcentajes como en papel, funciones y cambio de unidades."""
import ast
import math
import operator
import re
import unicodedata

OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Mod: operator.mod, ast.Pow: operator.pow}
CONST = {'pi': math.pi, 'e': math.e}


def _deg(fn):
    def run(x):
        out = fn(math.radians(x))
        if abs(out) > 1e15:
            raise ValueError('No existe')
        return 0.0 if abs(out) < 1e-15 else out
    return run


def _fact(x):
    if x != int(x) or not 0 <= x <= 170:
        raise ValueError('El factorial es para enteros de 0 a 170')
    return math.factorial(int(x))


FNS = {'raiz': math.sqrt, 'sen': _deg(math.sin), 'cos': _deg(math.cos), 'tan': _deg(math.tan), 'asen': lambda x: math.degrees(math.asin(x)), 'acos': lambda x: math.degrees(math.acos(x)),
       'atan': lambda x: math.degrees(math.atan(x)), 'ln': math.log, 'log': math.log10, 'abs': abs, 'fact': _fact, 'redondea': round}


def _visit(node, ans):
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.Name):
        if node.id == 'ans':
            return ans
        if node.id in CONST:
            return CONST[node.id]
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        a, b = _visit(node.left, ans), _visit(node.right, ans)
        if isinstance(node.op, ast.Pow) and abs(a) > 1 and abs(b) * math.log10(abs(a)) > 300:
            raise ValueError('Es demasiado grande')
        out = OPS[type(node.op)](a, b)
        if isinstance(out, complex):
            raise ValueError('No existe')
        return out
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub | ast.UAdd):
        value = _visit(node.operand, ans)
        return -value if isinstance(node.op, ast.USub) else value
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in FNS and len(node.args) == 1 and not node.keywords:
        return FNS[node.func.id](_visit(node.args[0], ans))
    raise ValueError('No entiendo esa cuenta')


NUM = r'(?:\d+(?:\.\d+)?|\.\d+)(?:e[+-]?\d+)?'


def _plain(text):
    text = text.lower().replace('²', '^2').replace('³', '^3').replace('√', 'raiz').replace('π', 'pi')
    s = ''.join(c for c in unicodedata.normalize('NFKD', text) if not unicodedata.combining(c))
    for a, b in (('×', '*'), ('·', '*'), ('÷', '/'), ('−', '-'), ('^', '**'), ('sin', 'sen')):
        s = s.replace(a, b)
    s = re.sub(r'(?<=\d)\.(?=\d{3}(?:\.\d{3})*(?:,|\b))(?=[\d.]*,)', '', s)                  # 1.234,5: el punto solo separa miles
    s = re.sub(r'(?<=\d),(?=\d)', '.', s)
    s = re.sub(r'(?<=\d)\s*x\s*(?=[\d(.])', '*', s)
    s = re.sub(rf'raiz\s*({NUM}|pi)', r'raiz(\1)', s)
    s = re.sub(rf'({NUM}|\))\s*!', lambda m: f'fact({m[1]})' if m[1] != ')' else m[0], s)
    while (m := re.search(r'\)\s*!', s)):                 # (3+2)!
        depth, k = 0, m.start()
        while k >= 0:
            depth += (s[k] == ')') - (s[k] == '(')
            if not depth:
                break
            k -= 1
        if k < 0:
            raise ValueError('Falta un paréntesis')
        s = s[:k] + 'fact' + s[k:m.start() + 1] + s[m.end():]
    s = re.sub(rf'({NUM})\s*%\s*de\s*', r'\1/100*', s)
    s = _percent(s)
    s = re.sub(r'(?<=[\d)])\s*(?=\()', '*', s)
    s = re.sub(r'(?<=\d)\s*(?=(?:pi|raiz|sen|cos|tan|asen|acos|atan|ln|log|ans)\b)', '*', s)
    return re.sub(r'(?<=\))\s*(?=[\da-z])', '*', s)


def _percent(s):
    """200 + 10 % es 220, como lo diría cualquiera."""
    while (m := re.search(rf'({NUM})\s*%(?!\s*[\d(])', s)):
        head = s[:m.start()].rstrip()
        base = head[:-1].strip() if head[-1:] in ('+', '-') else ''
        if base and base.count('(') == base.count(')') and base[-1] not in '+-*/(':
            s = f'({base}){head[-1]}({base})*{m[1]}/100{s[m.end():]}'
        else:
            s = f'{s[:m.start()]}({m[1]}/100){s[m.end():]}'
    return s


def solve(text, ans=0):
    """El número. ValueError con lo que se le puede decir a quien lo ha escrito."""
    text = text.strip().strip('=').strip()
    if not text or len(text) > 400:
        raise ValueError('Escribe una cuenta')
    s = _plain(text)
    s += ')' * max(0, s.count('(') - s.count(')'))        # lo que falta por cerrar, se cierra
    try:
        out = _visit(ast.parse(s, mode='eval').body, ans)
    except ZeroDivisionError:
        raise ValueError('No se puede dividir entre cero') from None
    except ValueError as error:
        raise ValueError('No existe' if 'math domain' in str(error) or 'expected' in str(error) or 'null' in str(error) else str(error)) from None
    except (SyntaxError, TypeError, OverflowError, RecursionError, MemoryError):
        raise ValueError('No entiendo esa cuenta') from None
    if isinstance(out, float) and not math.isfinite(out):
        raise ValueError('Es demasiado grande')
    return out


def show(value, group=True):
    """12345.5 → 12 345,5. Sin restos raros de la coma flotante."""
    if isinstance(value, float):
        value = float(f'{value:.12g}')
        if value == int(value) and abs(value) < 1e15:
            value = int(value)
    if isinstance(value, int) and abs(value) < 10 ** 15:
        text = str(abs(value))
        if group and len(text) > 4:
            text = f'{abs(value):,}'.replace(',', '\u202f')
        return ('−' if value < 0 else '') + text
    text = f'{value:.10g}' if isinstance(value, float) else f'{value:.10e}'
    sign, text = ('−', text[1:]) if text[0] == '-' else ('', text)
    if 'e' in text:
        base, power = text.split('e')
        base = base.rstrip('0').rstrip('.') if '.' in base else base
        return f"{sign}{base.replace('.', ',')} × 10^{int(power)}"
    whole, _, rest = text.partition('.')
    if group and len(whole) > 4:
        whole = f'{int(whole):,}'.replace(',', '\u202f')
    return sign + whole + (',' + rest if rest else '')


# ---------- unidades ----------
UNITS = {
    'Longitud': {'mm': .001, 'cm': .01, 'm': 1, 'km': 1000, 'pulgadas': .0254, 'pies': .3048, 'yardas': .9144, 'millas': 1609.344, 'millas náuticas': 1852},
    'Peso': {'mg': 1e-6, 'g': .001, 'kg': 1, 'toneladas': 1000, 'onzas': .028349523125, 'libras': .45359237},
    'Volumen': {'ml': .001, 'cl': .01, 'litros': 1, 'm³': 1000, 'cucharadas': .015, 'cucharaditas': .005, 'tazas': .25, 'galones': 3.785411784},
    'Superficie': {'cm²': 1e-4, 'm²': 1, 'hectáreas': 1e4, 'km²': 1e6, 'acres': 4046.8564224, 'pies²': .09290304},
    'Velocidad': {'km/h': 1 / 3.6, 'm/s': 1, 'mph': .44704, 'nudos': 1852 / 3600},
    'Tiempo': {'segundos': 1, 'minutos': 60, 'horas': 3600, 'días': 86400, 'semanas': 604800, 'años': 31557600},
    'Datos': {'KB': 1e3, 'MB': 1e6, 'GB': 1e9, 'TB': 1e12, 'MiB': 2 ** 20, 'GiB': 2 ** 30, 'TiB': 2 ** 40},
    'Energía': {'kJ': 1000, 'kcal': 4184, 'Wh': 3600, 'kWh': 3.6e6},
    'Temperatura': {'°C': 0, '°F': 0, 'K': 0}}
SAME = {'metro': 'm', 'metros': 'm', 'kilometro': 'km', 'kilometros': 'km', 'centimetro': 'cm', 'centimetros': 'cm', 'milimetros': 'mm', 'pulgada': 'pulgadas', 'pulg': 'pulgadas', 'in': 'pulgadas', 'pie': 'pies', 'ft': 'pies',
        'milla': 'millas', 'mi': 'millas', 'gramo': 'g', 'gramos': 'g', 'kilo': 'kg', 'kilos': 'kg', 'kilogramos': 'kg', 'libra': 'libras', 'lb': 'libras', 'lbs': 'libras', 'onza': 'onzas', 'oz': 'onzas', 'tonelada': 'toneladas',
        'litro': 'litros', 'l': 'litros', 'mililitros': 'ml', 'taza': 'tazas', 'galon': 'galones', 'cucharada': 'cucharadas', 'cucharadita': 'cucharaditas', 'm3': 'm³', 'm2': 'm²', 'cm2': 'cm²', 'km2': 'km²', 'ha': 'hectáreas', 'hectarea': 'hectáreas',
        'acre': 'acres', 'kmh': 'km/h', 'nudo': 'nudos', 's': 'segundos', 'seg': 'segundos', 'segundo': 'segundos', 'min': 'minutos', 'minuto': 'minutos', 'h': 'horas', 'hora': 'horas', 'dia': 'días', 'semana': 'semanas', 'ano': 'años',
        'c': '°C', 'grados': '°C', 'centigrados': '°C', 'celsius': '°C', 'f': '°F', 'fahrenheit': '°F', 'kelvin': 'K', 'calorias': 'kcal'}


def _low(text):
    return ''.join(c for c in unicodedata.normalize('NFD', text.lower().strip().lstrip('º°')) if not unicodedata.combining(c))


NAMES = {**{_low(u): u for rows in UNITS.values() for u in rows}, **SAME}


def convert(value, one, two):
    kind = next((k for k, rows in UNITS.items() if one in rows and two in rows), None)
    if kind is None:
        raise ValueError('Esas dos cosas no se miden igual')
    if kind == 'Temperatura':
        c = value if one == '°C' else (value - 32) / 1.8 if one == '°F' else value - 273.15
        return c if two == '°C' else c * 1.8 + 32 if two == '°F' else c + 273.15
    return value * UNITS[kind][one] / UNITS[kind][two]


def asked(text):
    """«12 km en millas» → (valor, de, a). None si no va de unidades."""
    m = re.fullmatch(r'(.*[\d)])\s*([^\d\s()+\-*]+[23]?)\s+(?:a|en|son)\s+(?:cuant[oa]s?\s+)?(.+)', text.strip().rstrip('?').lower())
    if not m:
        return None
    one, two = NAMES.get(_low(m[2])), NAMES.get(_low(m[3]))
    return (solve(m[1]), one, two) if one and two else None


def answer(text, ans=0):
    """(número, texto) para una cuenta o un cambio de unidades."""
    if got := asked(text):
        value = convert(*got)
        return value, f'{show(value)} {got[2]}'
    value = solve(text, ans)
    return value, show(value)
