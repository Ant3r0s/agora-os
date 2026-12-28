"""La cámara de los gestos, dentro del marco de una ventana: cuánto se aparta la aplicación y dónde queda la cámara. Sin Qt."""
RIM = 8                         # lo que asoma el marco de colores de la cámara
SEAM = 10                       # aire entre la aplicación y la cámara
REACH = 70                      # a esta distancia de un borde, se une
SIDES = ('izquierda', 'derecha', 'arriba', 'abajo')
LEAST = 112                     # más estrecha no se distingue la mano
ROOM = {True: (LEAST + RIM + SEAM, 0), False: (0, LEAST * 9 // 16 + RIM + SEAM)}      # lo que hay que guardarle, de lado o de pie


def lateral(side):
    return side in ('izquierda', 'derecha')


def side_of(frame, box):
    """El borde de esa ventana al que se ha acercado la cámara, o '' si está en medio o fuera."""
    x, y, w, h = frame
    a, b, c, d = box
    mid = a + c / 2, b + d / 2
    if not (x - 12 <= mid[0] <= x + w + 12 and y - 12 <= mid[1] <= y + h + 12):
        return ''
    away = {'izquierda': a - x, 'derecha': x + w - a - c, 'arriba': b - y + 14, 'abajo': y + h - b - d + 14}      # en una esquina, mejor de lado
    side = min(away, key=away.get)
    return side if away[side] <= REACH else ''


def along(frame, box, side):
    """A qué altura del borde, de 0 a 1."""
    k = 1 if lateral(side) else 0
    return min(1, max(0, (box[k] - frame[k]) / max(1, frame[k + 2] - box[k + 2])))


def carve(hole, side, at, want, least=(0, 0)):
    """Reparte el hueco de una aplicación: (lo que le queda, la cámara, los trozos libres a su lado). None si no caben las dos."""
    x, y, w, h = hole
    if lateral(side):
        wide = min(want[0], w * .36, w - RIM - SEAM - max(200, least[0]), (h - 2 * RIM) * 16 / 9)
    else:
        wide = min(want[0], w - 2 * RIM, min(h * .42, h - RIM - SEAM - max(140, least[1])) * 16 / 9)
    if wide < LEAST:
        return None
    wide = int(wide)
    high = round(wide * 9 / 16)
    if lateral(side):
        strip, top = wide + RIM + SEAM, round(y + RIM + at * (h - high - 2 * RIM))
        left = x if side == 'izquierda' else x + w - wide
        rest = (x + strip if side == 'izquierda' else x, y, w - strip, h)
        free = [(left, y, wide, top - y - RIM - 6), (left, top + high + RIM + 6, wide, y + h - top - high - RIM - 6)]
    else:
        strip, left = high + RIM + SEAM, round(x + RIM + at * (w - wide - 2 * RIM))
        top = y if side == 'arriba' else y + h - high
        rest = (x, y + strip if side == 'arriba' else y, w, h - strip)
        free = [(x, top, left - x - RIM - 10, high), (left + wide + RIM + 10, top, x + w - left - wide - RIM - 10, high)]
    return rest, (left, top, wide, high), free
