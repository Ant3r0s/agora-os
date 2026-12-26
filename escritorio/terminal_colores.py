"""Los colores de las terminales de Ágora, de noche y de día. En el orden de siempre: negro, rojo, verde, amarillo, azul, magenta, cian y blanco."""
FACES = ['MesloLGM Nerd Font Mono', 'Hack', 'Adwaita Mono', 'DejaVu Sans Mono', 'monospace']
NAMES = ('black', 'red', 'green', 'brown', 'blue', 'magenta', 'cyan', 'white')
NIGHT = {'black': '#5b7480', 'red': '#ff7d7a', 'green': '#7cf0b4', 'brown': '#ffd38a', 'blue': '#7cc4f0', 'magenta': '#e79bf0', 'cyan': '#8fe9e4', 'white': '#f6f4ee',
         'brightblack': '#8ba3ad', 'brightred': '#ffa09b', 'brightgreen': '#a8f7cf', 'brightbrown': '#ffe4b0', 'brightblue': '#a9dcff', 'brightmagenta': '#f3c0f8', 'brightcyan': '#bdf5f1', 'brightwhite': '#ffffff'}
DAY = {'black': '#3d565c', 'red': '#b3261e', 'green': '#0f7a5c', 'brown': '#8a5a00', 'blue': '#1c5fa8', 'magenta': '#8a3aa0', 'cyan': '#0b7285', 'white': '#10262d',
       'brightblack': '#5f7a7c', 'brightred': '#c9403a', 'brightgreen': '#14906d', 'brightbrown': '#a36b00', 'brightblue': '#2a74c4', 'brightmagenta': '#a24cb8', 'brightcyan': '#11879c', 'brightwhite': '#000000'}


def sixteen(dark):
    table = NIGHT if dark else DAY
    return [table[prefix + name] for prefix in ('', 'bright') for name in NAMES]
