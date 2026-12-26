#!/usr/bin/env python3
"""Una vez a la semana mira si hay actualizaciones y lo dice arriba, con un botón. Ni descarga ni instala nada.

    novedades.py mira
"""
import subprocess
import sys
from pathlib import Path


def words(rows):
    n, eye = len(rows), [r['nombre'] for r in rows if r['ojo']]
    text = '1 programa tiene versión nueva' if n == 1 else f'{n} programas tienen versión nueva'
    return text + (f", entre ellos {'el sistema' if any(x.startswith('linux') for x in eye) else eye[0]}." if eye else '.')


def look():
    import hoy_motor
    import nimbo_actualizar
    rows = nimbo_actualizar.pending()
    if not rows or hoy_motor.busy():
        return
    got = subprocess.run(['notify-send', '-a', 'Ágora', '-i', 'nimbo-centro', '-A', 'ver=Ver qué cambia', '--', 'Hay novedades para tu equipo', words(rows)], capture_output=True, text=True, timeout=1500, check=False)
    if got.stdout.strip() == 'ver':
        subprocess.run(['gdbus', 'call', '--session', '--dest', 'org.nimbo.Centro', '--object-path', '/Centro', '--method', 'org.nimbo.Centro.Ir', 'pagina:taller/actualizar'], capture_output=True, timeout=10, check=False)


if __name__ == '__main__':
    sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path.home() / '.local/share/taller')]
    if sys.argv[1:] == ['mira']:
        try:
            look()
        except (RuntimeError, OSError, subprocess.SubprocessError) as error:
            print(str(error)[:200])                      # sin red no se molesta a nadie: la semana que viene será
    else:
        print(__doc__)
