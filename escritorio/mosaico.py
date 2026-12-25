"""Reparto de ventanas: un árbol de cortes. Mover o estirar una hace que las demás ocupen el hueco.

Una hoja es la clave de una ventana; un corte es {'d': 'h'|'v', 's': parte del primero, 'a': …, 'b': …}.
'h' pone uno al lado del otro y 'v' uno encima del otro. Sin Qt: se prueba solo.
"""
LEAST = .16                     # nadie se queda con menos de esta parte de su corte


def leaves(tree):
    if tree is None:
        return []
    return [tree] if isinstance(tree, str) else leaves(tree['a']) + leaves(tree['b'])


def valid(tree):
    """Lo guardado puede venir de otra versión: o es un árbol sano o nada."""
    if isinstance(tree, str):
        return tree
    if isinstance(tree, dict) and tree.get('d') in ('h', 'v') and isinstance(tree.get('s'), (int, float)):
        a, b = valid(tree.get('a')), valid(tree.get('b'))
        if a and b and not set(leaves(a)) & set(leaves(b)):
            return {'d': tree['d'], 's': min(1 - LEAST, max(LEAST, tree['s'])), 'a': a, 'b': b}
        return a or b
    return None


def without(tree, key):
    """El árbol sin esa ventana: su hermana se queda con todo el hueco."""
    if tree is None or tree == key:
        return None
    if isinstance(tree, str):
        return tree
    a, b = without(tree['a'], key), without(tree['b'], key)
    return {**tree, 'a': a, 'b': b} if a and b else a or b


def only(tree, keys):
    for key in leaves(tree):
        if key not in keys:
            tree = without(tree, key)
    return tree


def beside(tree, target, key, side):
    """Pone key pegada a target por ese lado: izquierda, derecha, arriba o abajo."""
    tree = without(tree, key)
    if tree is None:
        return key
    if target not in leaves(tree):
        target = leaves(tree)[-1]

    def walk(node):
        if node == target:
            way, first = ('h' if side in ('izquierda', 'derecha') else 'v'), side in ('izquierda', 'arriba')
            return {'d': way, 's': .5, 'a': key if first else node, 'b': node if first else key}
        return node if isinstance(node, str) else {**node, 'a': walk(node['a']), 'b': walk(node['b'])}
    return walk(tree)


def swap(tree, one, two):
    if isinstance(tree, str):
        return two if tree == one else one if tree == two else tree
    return {**tree, 'a': swap(tree['a'], one, two), 'b': swap(tree['b'], one, two)} if tree else tree


def spread(keys, wide=True):
    """Un reparto parejo: dos al lado; con más, la primera grande y las otras apiladas."""
    keys = list(keys)
    if len(keys) < 2:
        return keys[0] if keys else None
    if len(keys) == 2:
        return {'d': 'h' if wide else 'v', 's': .5, 'a': keys[0], 'b': keys[1]}
    if len(keys) == 4:
        return {'d': 'h', 's': .5, 'a': spread(keys[:2], False), 'b': spread(keys[2:], False)}
    return {'d': 'h', 's': .58, 'a': keys[0], 'b': spread(keys[1:], False)}


def _cut(tree, rect, gap):
    x, y, w, h = rect
    if tree['d'] == 'h':
        first = round((w - gap) * tree['s'])
        return (x, y, first, h), (x + first + gap, y, w - gap - first, h), (x + first, y, gap, h)
    first = round((h - gap) * tree['s'])
    return (x, y, w, first), (x, y + first + gap, w, h - gap - first), (x, y + first, w, gap)


def rects(tree, rect, gap):
    """{ventana: (x, y, ancho, alto)}"""
    if tree is None:
        return {}
    if isinstance(tree, str):
        return {tree: tuple(rect)}
    a, b, _ = _cut(tree, rect, gap)
    return {**rects(tree['a'], a, gap), **rects(tree['b'], b, gap)}


def seams(tree, rect, gap, path=''):
    """Cada junta: (camino, 'h'|'v', rectángulo, largo que reparte, ventanas de un lado, del otro)."""
    if tree is None or isinstance(tree, str):
        return []
    a, b, line = _cut(tree, rect, gap)
    room = (rect[2] if tree['d'] == 'h' else rect[3]) - gap
    return [(path, tree['d'], line, room, leaves(tree['a']), leaves(tree['b']))] + seams(tree['a'], a, gap, path + 'a') + seams(tree['b'], b, gap, path + 'b')


def stretch(tree, path, part):
    """Mueve una junta añadiendo esa parte (de 0 a 1) al primero de los dos."""
    if isinstance(tree, str) or tree is None:
        return tree
    if path:
        return {**tree, path[0]: stretch(tree[path[0]], path[1:], part)}
    return {**tree, 's': min(1 - LEAST, max(LEAST, tree['s'] + part))}


def zone(rect, x, y):
    """Dónde caería algo soltado ahí: un lado, o 'cambio' si es en el centro."""
    u, v = (x - rect[0]) / max(1, rect[2]), (y - rect[1]) / max(1, rect[3])
    if .34 < u < .66 and .3 < v < .7:
        return 'cambio'
    return min((('izquierda', u), ('derecha', 1 - u), ('arriba', v), ('abajo', 1 - v)), key=lambda r: r[1])[0]
