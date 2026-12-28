"""La cámara de los gestos, fundida con el borde de una ventana: en qué borde y dónde exactamente. La ventana no cambia de tamaño. Sin Qt."""
REACH = 70                      # a esta distancia de un borde, se une
CORNER = 40                     # y a esta de una esquina, se va a ella
SIDES = ('izquierda', 'derecha', 'arriba', 'abajo')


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


def nest(hole, side, at, want, pad=0):
    """(la cámara, si toca la esquina del principio, si toca la del final), pegada por dentro a ese borde. None si no cabe."""
    x, y, w, h = hole
    wide = int(min(want[0], w * .6, (h * .6) * 16 / 9))
    if wide < 100:
        return None
    high = round(wide * 9 / 16)
    if lateral(side):
        room, k = h - high, y
    else:
        room, k = w - wide, x
    go = round(room * at)
    first, last = go < CORNER, room - go < CORNER
    go = k + (pad if first else room - pad if last else go)
    if lateral(side):
        return (x + pad if side == 'izquierda' else x + w - wide - pad, go, wide, high), first, last
    return (go, y + pad if side == 'arriba' else y + h - high - pad, wide, high), first, last
