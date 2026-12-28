"""Pedir un trozo de pantalla desde otro programa, sin cargar GTK en él: lo elige recorte.py en su propio proceso."""
import subprocess
from pathlib import Path


def pick(out, wait=120):
    """True si se ha elegido algo y está en ese archivo."""
    out = Path(out)
    out.unlink(missing_ok=True)
    try:
        subprocess.run(['/usr/bin/python', str(Path(__file__).resolve().with_name('recorte.py')), str(out)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, timeout=wait, check=False)
    except subprocess.TimeoutExpired:
        return False
    return out.is_file() and out.stat().st_size > 0
