"""El parte del día, solo cuando se pide. Los datos del PC los reúne Ágora sin gastar motor."""
import shutil
import time
from pathlib import Path


def local():
    import psutil
    from nimbo_programadas import rows, when
    disk, memory = shutil.disk_usage(Path.home()), psutil.virtual_memory()
    lines = [f'Hoy es {time.strftime("%Y-%m-%d, %H:%M")}.', f'Disco: {disk.free / 2**30:.0f} GB libres de {disk.total / 2**30:.0f}.', f'RAM: {memory.available / 2**30:.1f} GB disponibles de {memory.total / 2**30:.1f}.']
    try:
        from nimbo_largo import list_jobs
        lines += ['Encargo reciente: ' + j['status'] + ' · ' + j.get('goal', '')[:120] for j in list_jobs()[:4]]
    except Exception:
        pass
    lines += ['Programada: ' + when(r) + ' · ' + r['texto'][:100] for r in rows() if r.get('activa')][:8]
    return '\n'.join(lines)


def prompt():
    return ('Dame el parte del día, en menos de 200 palabras y sin relleno. Mira, solo leyendo: mi agenda de hoy y mañana, y el correo importante sin leer de las últimas 24 horas en todas las cuentas '
            'que tengas conectadas (di de cuál es cada uno). Señala lo que necesita respuesta o decisión y lo que puede esperar. Añade el estado del PC solo si algo pide atención. '
            'No respondas correos, no los marques ni cambies nada. Si no tienes acceso al correo o a la agenda, dilo en una línea.')


def route():
    """Con el correo conectado en Claude, el parte lo hace Claude aunque estés pensando con Codex."""
    import nimbo_claude
    import nimbo_routing
    now = nimbo_routing.selected()
    if not nimbo_claude.is_claude(now) and any(r['ok'] for r in nimbo_claude.accounts() if r['name'] in ('Gmail', 'Google Calendar')):
        return 'claude'
    return now
