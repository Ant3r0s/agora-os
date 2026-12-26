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


def h(s, a, b):
    return {'d': 'h', 's': s, 'a': a, 'b': b}


def v(s, a, b):
    return {'d': 'v', 's': s, 'a': a, 'b': b}


# Las formas que se ofrecen para cada número de ventanas. Las hojas son huecos: '0' es el principal.
FORMS = {
    2: (('A medias', h(.5, '0', '1')), ('Una grande', h(.68, '0', '1')), ('Una sobre otra', v(.5, '0', '1'))),
    3: (('Una grande y dos', h(.6, '0', v(.5, '1', '2'))), ('Tres columnas', h(1 / 3, '0', h(.5, '1', '2'))), ('Dos y una ancha', v(.55, h(.5, '0', '1'), '2')), ('En el centro la grande', h(.24, '1', h(.684, '0', '2')))),
    4: (('Cuatro esquinas', h(.5, v(.5, '0', '2'), v(.5, '1', '3'))), ('Una grande y tres', h(.62, '0', v(1 / 3, '1', v(.5, '2', '3')))), ('Una ancha y tres', v(.6, '0', h(1 / 3, '1', h(.5, '2', '3')))), ('Cuatro columnas', h(.5, h(.5, '0', '1'), h(.5, '2', '3')))),
    5: (('Una grande y cuatro', h(.44, '0', h(.5, v(.5, '1', '3'), v(.5, '2', '4')))), ('Dos y tres', v(.5, h(.5, '0', '1'), h(1 / 3, '2', h(.5, '3', '4')))), ('En el centro la grande', h(.26, v(.5, '1', '3'), h(.65, '0', v(.5, '2', '4'))))),
    6: (('Seis iguales', h(1 / 3, v(.5, '0', '3'), h(.5, v(.5, '1', '4'), v(.5, '2', '5')))), ('Una grande y cinco', v(.64, h(.66, '0', v(.5, '1', '2')), h(1 / 3, '3', h(.5, '4', '5'))))),
}


def fill(form, keys):
    """La forma con esas ventanas dentro, por orden. Si sobran huecos, los vecinos los ocupan."""
    names = {str(k): key for k, key in enumerate(keys)}

    def walk(node):
        if isinstance(node, str):
            return names.get(node)
        a, b = walk(node['a']), walk(node['b'])
        return {**node, 'a': a, 'b': b} if a and b else a or b
    return walk(form)


def blank(tree):
    """Lo contrario: el reparto que tienes, sin ventanas, para guardarlo como forma tuya."""
    names = {key: str(k) for k, key in enumerate(leaves(tree))}

    def walk(node):
        return names[node] if isinstance(node, str) else {'d': node['d'], 's': round(node['s'], 3), 'a': walk(node['a']), 'b': walk(node['b'])}
    return walk(tree) if tree else None


def spread(keys, wide=True):
    """Un reparto parejo con la primera forma de las de ese número."""
    keys = list(keys)
    if len(keys) < 2:
        return keys[0] if keys else None
    if len(keys) == 2:
        return h(.5, *keys) if wide else v(.5, *keys)
    return fill(FORMS[len(keys)][0][1], keys) if len(keys) in FORMS else h(.5, keys[0], spread(keys[1:], False))


def least(tree, sizes, gap):
    """Lo mínimo (ancho, alto) que necesita ese reparto para que nadie se salga de su hueco."""
    if isinstance(tree, str):
        return tuple(sizes.get(tree, (0, 0)))
    a, b = least(tree['a'], sizes, gap), least(tree['b'], sizes, gap)
    return (a[0] + b[0] + gap, max(a[1], b[1])) if tree['d'] == 'h' else (max(a[0], b[0]), a[1] + b[1] + gap)


def suit(tree, rect, sizes, gap):
    """El mismo reparto, cediendo lo justo a los programas que no pueden hacerse tan pequeños."""
    if tree is None or isinstance(tree, str):
        return tree
    k = 0 if tree['d'] == 'h' else 1
    free = max(1, rect[2 + k] - gap)
    a, b = least(tree['a'], sizes, gap)[k], least(tree['b'], sizes, gap)[k]
    part = min(1 - b / free, max(a / free, tree['s'])) if a + b <= free else a / (a + b)
    now = {**tree, 's': min(1 - LEAST, max(LEAST, part))}      # apretado, pero nadie desaparece
    one, two, _ = _cut(now, rect, gap)
    return {**now, 'a': suit(tree['a'], one, sizes, gap), 'b': suit(tree['b'], two, sizes, gap)}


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
