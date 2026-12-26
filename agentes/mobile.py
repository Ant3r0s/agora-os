#!/usr/bin/env python3
"""Publish fixed Ágora commands to already configured KDE Connect devices."""
import json
import re
import shutil
import subprocess
from pathlib import Path

from PyQt6.QtCore import QByteArray, QSettings

HOME = Path.home()
TALLER = HOME / ".local/share/taller"
LOCK = "/usr/bin/qdbus6 org.freedesktop.ScreenSaver /ScreenSaver org.freedesktop.ScreenSaver.Lock"
COMMANDS = {
    "play": ("Ágora · Pausar o seguir", "/usr/bin/playerctl play-pause"),
    "next": ("Ágora · Siguiente", "/usr/bin/playerctl next"),
    "lower": ("Ágora · Bajar volumen", "/usr/bin/wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-"),
    "raise": ("Ágora · Subir volumen", "/usr/bin/wpctl set-volume --limit 1.0 @DEFAULT_AUDIO_SINK@ 5%+"),
    "lock": ("Ágora · Bloquear equipo", LOCK),
    "work": ("Ágora · Escena Curro", f"/usr/bin/python {TALLER}/workspace.py scene curro"),
    "sofa": ("Ágora · Escena Sofá", f"/usr/bin/python {TALLER}/workspace.py scene sofa"),
    "ocr": ("Ágora · Leer última foto recibida", f"/usr/bin/python {TALLER}/archive.py --ultima-foto"),
    "archive": ("Ágora · Abrir carpeta de entrada", f"/usr/bin/xdg-open {HOME}/Documents/Taller/Entrada"),
}


def register():
    count = 0
    for config in (HOME / ".config/kdeconnect").glob("*/kdeconnect_runcommand/config"):
        device = config.parents[1].name
        if not re.fullmatch(r"[a-zA-Z0-9_]+", device):
            continue
        recovery = HOME / ".local/state/taller/mandos" / device
        recovery.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not (recovery / "config").exists():
            shutil.copy2(config, recovery / "config")
        prefs = QSettings(str(config), QSettings.Format.IniFormat)
        value = prefs.value("commands", QByteArray(b"{}"))
        commands = json.loads(bytes(value) if isinstance(value, QByteArray) else value)
        commands = {key: value for key, value in commands.items() if not key.startswith("neon-")}
        commands.update({"taller-" + key: {"name": name, "command": command}
                         for key, (name, command) in COMMANDS.items()})
        prefs.setValue("commands", QByteArray(json.dumps(commands, ensure_ascii=False).encode()))
        prefs.sync()
        if prefs.status() != QSettings.Status.NoError:
            raise OSError("KDE Connect no pudo guardar los comandos.")
        subprocess.run(["gdbus", "emit", "--session", "--object-path",
                        f"/kdeconnect/{device}/kdeconnect_runcommand",
                        "--signal", "org.kde.kdeconnect.config.configChanged"], check=False)
        count += 1
    print(f"{len(COMMANDS)} comandos por dispositivo · {count} dispositivos con comandos configurados.")


if __name__ == "__main__":
    register()
