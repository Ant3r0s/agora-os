"""Código QR mínimo (versión 5, corrección L, hasta 106 caracteres). Sin dependencias."""
SIDE = 37


def _field():
    exp, log, x = [0] * 512, [0] * 256, 1
    for i in range(255):
        exp[i], log[x] = x, i
        x = x << 1 ^ (0x11d if x & 128 else 0)
    for i in range(255, 512):
        exp[i] = exp[i - 255]
    return exp, log


EXP, LOG = _field()


def correction(data, count=26):
    gen = [1]
    for i in range(count):
        new = gen + [0]
        for j, g in enumerate(gen):
            if g:
                new[j + 1] ^= EXP[LOG[g] + i]
        gen = new
    rest = list(data) + [0] * count
    for i in range(len(data)):
        lead = rest[i]
        if lead:
            for j, g in enumerate(gen):
                if g:
                    rest[i + j] ^= EXP[LOG[g] + LOG[lead]]
    return rest[-count:]


def matrix(text):
    raw = text.encode()
    if len(raw) > 106:
        raise ValueError('Texto demasiado largo para el QR')
    bits = '0100' + f'{len(raw):08b}' + ''.join(f'{b:08b}' for b in raw)
    bits = (bits + '0000')[:864]
    bits += '0' * (-len(bits) % 8)
    data = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]
    data += [(0xec, 0x11)[i % 2] for i in range(108 - len(data))]
    stream = ''.join(f'{b:08b}' for b in data + correction(data)) + '0' * 7
    grid, fixed = [[0] * SIDE for _ in range(SIDE)], [[False] * SIDE for _ in range(SIDE)]

    def put(r, c, v):
        if 0 <= r < SIDE and 0 <= c < SIDE:
            grid[r][c], fixed[r][c] = int(v), True
    for top, left in ((0, 0), (0, SIDE - 7), (SIDE - 7, 0)):
        for r in range(-1, 8):
            for c in range(-1, 8):
                put(top + r, left + c, 0 <= r <= 6 and 0 <= c <= 6 and (r in (0, 6) or c in (0, 6) or 2 <= r <= 4 and 2 <= c <= 4))
    for r in range(-2, 3):
        for c in range(-2, 3):
            put(30 + r, 30 + c, max(abs(r), abs(c)) != 1)
    for i in range(8, SIDE - 8):
        put(6, i, i % 2 == 0)
        put(i, 6, i % 2 == 0)
    form = 0b111011111000100                  # corrección L, máscara 0
    for i in range(15):
        bit = form >> (14 - i) & 1
        put(*((8, i) if i < 6 else (8, 7) if i == 6 else (8, 8) if i == 7 else (7, 8) if i == 8 else (14 - i, 8)), bit)
        put(*((SIDE - 1 - i, 8) if i < 7 else (8, SIDE - 15 + i)), bit)
    put(SIDE - 8, 8, 1)
    at, up = 0, True
    column = SIDE - 1
    while column > 0:
        if column == 6:
            column -= 1
        for r in (range(SIDE - 1, -1, -1) if up else range(SIDE)):
            for c in (column, column - 1):
                if not fixed[r][c]:
                    grid[r][c] = int(stream[at]) ^ ((r + c) % 2 == 0)
                    at += 1
        up = not up
        column -= 2
    return grid


def pixmap(text, scale=6):
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QColor, QPainter, QPixmap
    picture = QPixmap((SIDE + 8) * scale, (SIDE + 8) * scale)
    picture.fill(QColor('#ffffff'))
    p = QPainter(picture)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor('#16324a'))
    for r, row in enumerate(matrix(text)):
        for c, v in enumerate(row):
            if v:
                p.drawRect((c + 4) * scale, (r + 4) * scale, scale, scale)
    p.end()
    return picture
