"""Additional Nimbo commands and conservative parsing for explicit multi-step orders."""
import re
import sys
import unicodedata
from pathlib import Path

import voice_commands
from forja import create_and_test

from city_core import execute as core_execute, fold, parse as core_parse, run, scoped

PLUS = Path.home() / ".local/share/taller"
WORD_NUMBERS = {"uno": "1", "dos": "2", "tres": "3", "cuatro": "4"}
LEAD = (
    r"(?:abre|bre|abra|busca(?:me)?|busque|buscar|busqua|envia|manda(?:lo|la)?|mueve(?:lo|la)?|lleva(?:lo|la)?|"
    r"ensena(?:me)?|muestra(?:me)?|dime|lista|arranca|inicia|deten|para|"
    r"activa|revisa|extrae|baja|sube|pausa|reanuda|crea|borra|"
    r"lee|anota|enciende|apaga|pon|cambia|estado|modo|guarda|graba|recupera|restaura|carga|trae(?:lo|la)?|maximiza(?:lo|la)?|minimiza(?:lo|la)?)\b"
)
CONNECTOR = re.compile(r"(?:\s*;\s*|\s*,\s*(?=y\b)|\s+(?:y\s+luego|luego|despues|y)\s+)(?=" + LEAD + ")", re.I)


def split_commands(text):
    text = unicodedata.normalize("NFC", text)
    folded = fold(text)
    starts = [0]
    ends = []
    for match in CONNECTOR.finditer(folded):
        ends.append(match.start())
        starts.append(match.end())
    ends.append(len(text))
    parts = [text[start:end].strip(" ,;.!") for start, end in zip(starts, ends)]
    return [part.removeprefix("y ").strip() for part in parts if part]


# Aplicaciones verificadas del escritorio. Las consultas nunca se pasan a un shell.
APPS = {
    "firefox":"firefox", "chrome":"google-chrome", "discord":"discord", "telegram":"org.telegram.desktop",
    "dolphin":"org.kde.dolphin","archivos":"org.kde.dolphin","terminal":"org.kde.konsole",
    "konsole":"org.kde.konsole","ajustes":"systemsettings","preferencias":"systemsettings",
    "monitor del sistema":"org.kde.plasma-systemmonitor","vlc":"vlc","obs":"com.obsproject.Studio",
    "obsidian":"obsidian","writer":"libreoffice-writer","calc":"libreoffice-calc",
    "impress":"libreoffice-impress","chatgpt":"chatgpt","manual":"taller-cuaderno",
    "rueda":"taller-rueda","agentes":"taller-agentes","diagnostico":"taller-diagnostico",
}

def desktop_query(plain):
    q=plain.strip("¿?!. ")
    if q in ("aplicaciones disponibles","que aplicaciones puedes abrir","lista tus aplicaciones"):
        return "system","catalogo",(),False
    if q in ("estado de bateria","estado de la bateria","cuanta bateria queda","bateria"):
        return "system","bateria",(),False
    if q in ("estado de audio","estado del audio","volumen actual"):
        return "media","nivel",(),False
    if q in ("estado del brillo","brillo actual","brillo del portatil"):
        return "system","luz",(),False
    app=re.fullmatch(r"(?:abre|lanza|inicia|arranca) (?:el |la |los |las )?(.+)",q)
    if app and app[1] in APPS and app[1]!="chrome":
        return "system","aplicacion",(app[1],),False
    level=re.fullmatch(r"(?:pon(?:me)? |ajusta |cambia |baja |sube )?(?:el )?(brillo|volumen)(?: del portatil)? (?:al? )?(\d{1,3})\s*(?:%|por ciento)?",q)
    if level:
        n=int(level[2])
        if n>100 or (level[1]=="brillo" and n<10):
            raise ValueError("Elige 10–100 para brillo o 0–100 para volumen.")
        return ("system" if level[1]=="brillo" else "media"),level[1]+"_fijo",(str(n),),False

def desktop_do(action,args):
    if action=="catalogo":
        return "Puedes abrir " + ", ".join(sorted(APPS))
    if action=="aplicacion":
        key=args[0]
        run(["/usr/bin/gtk-launch",APPS[key]+".desktop"],timeout=8)
        return "Solicitud de apertura enviada a "+key+"."
    if action=="bateria":
        reports=[]
        for path in Path("/sys/class/power_supply").glob("BAT*"):
            if (path/"capacity").is_file():
                reports.append(path.name+" · "+(path/"capacity").read_text().strip()+"% · "+(path/"status").read_text().strip())
        return " · ".join(reports) or "El sistema no detecta una batería."
    if action in ("luz","brillo_fijo"):
        if args:run(["brightnessctl","-c","backlight","set",args[0]+"%"])
        return "Brillo del portátil · "+run(["brightnessctl","-c","backlight","-m"]).split(",")[3]
    if action in ("nivel","volumen_fijo"):
        if args:run(["wpctl","set-volume","@DEFAULT_AUDIO_SINK@",args[0]+"%"])
        return run(["wpctl","get-volume","@DEFAULT_AUDIO_SINK@"])

def parse(text, previous=None, context=""):
    text = unicodedata.normalize("NFC", text).strip().rstrip(".!?")
    plain = fold(text)
    desktop = desktop_query(plain)
    if desktop: return desktop
    for key, pattern in {
        "eventos": r"(?:(?:abre|mira|revisa|muestra|consulta) (?:el |los )?)?(?:visor de eventos|eventos del sistema|errores recientes|registro de errores)",
        "fallos": r"(?:servicios fallidos|que (?:ha fallado|falla)|revisa (?:los )?(?:errores|fallos)(?: del sistema)?)",
        "memoria": r"(?:que (?:consume|gasta) mas(?: (?:ram|memoria))?|consumo de ram|procesos pesados)",
        "proyectos": r"(?:(?:lista|muestrame|dime) (?:mis |los )?)?(?:ultimos proyectos|proyectos recientes)",
        "pantallas": r"(?:pantallas activas|que pantallas tengo|estado del hdmi)",
    }.items():
        if re.fullmatch(pattern, plain.strip("¿?.")):
            return "audit", key, (), False
    extra = voice_commands.parse(text, plain, previous, context)
    if extra:
        return extra
    if plain in ("modo curro", "escena curro", "activa modo curro", "ponme a currar", "modo trabajo", "activa la escena curro"):
        return "system", "taller_scene", ("curro",), False
    if plain in ("modo sofa", "escena sofa", "activa modo sofa", "activa la escena sofa", "ponme modo sofa"):
        return "system", "taller_scene", ("sofa",), False
    if plain in ("diagnostico", "diagnostico del sistema", "diagnostico wifi", "revisa el wifi", "que le pasa al wifi"):
        return "system", "taller_health", (), False
    if re.fullmatch(r"(?:ensename|muestrame|dime) (?:como va|el estado de) docker", plain):
        return "docker", "containers", (), False
    if re.fullmatch(r"(?:dime|revisa|consulta|ensename|muestrame) (?:el )?estado del disco", plain):
        return "system", "disk", (), False
    if plain.startswith("estado git de "):
        repository = scoped(text[len("estado git de "):])
        if not repository.is_dir():
            raise ValueError("Indica la carpeta de un repositorio Git.")
        return "system", "taller_git", (str(repository),), False
    for prefix, action in (("busca en mis documentos ", "taller_search"), ("extrae texto de ", "taller_extract"),
                           ("lee en voz alta ", "taller_extract")):
        if plain.startswith(prefix):
            return "research", action, (text[len(prefix):],), False
    desk = re.fullmatch(r"(?:cambia|ve|salta) al escritorio (\d|uno|dos|tres|cuatro)(?: (?:del|en(?: el)?) (portatil|hdmi))?", plain)
    if desk:
        number = WORD_NUMBERS.get(desk[1], desk[1])
        if not 1 <= int(number) <= 4:
            raise ValueError("Elige un escritorio del 1 al 4.")
        return "system", "taller_desktop", (desk[2] or "activo", number), False
    move = re.fullmatch(r"(?:mueve|manda(?:lo|la)?|lleva(?:lo|la)?|envia)(?: (?:la ventana|chrome|el terminal))? al escritorio (\d|uno|dos|tres|cuatro)(?: (?:del|en(?: el)?) (portatil|hdmi))?", plain)
    if move:
        number = WORD_NUMBERS.get(move[1], move[1])
        if not 1 <= int(number) <= 4:
            raise ValueError("Elige un escritorio del 1 al 4.")
        app = "chrome" if "chrome" in plain or previous and previous[0] == "web" else ("terminal" if "terminal" in plain else "activa")
        return "system", "taller_move", (app, move[2] or "activo", number), False
    parsed = core_parse(text)
    if parsed and parsed[0] == "files" and parsed[1] in {"mkdir", "inbox"}:
        return (*parsed[:3], True)
    return parsed


def parse_chain(text, context=""):
    parts = split_commands(text)
    if len(parts) < 2:
        return None
    if len(parts) > 8:
        raise ValueError("Puedes encadenar hasta ocho pasos.")
    result = []
    for part in parts:
        previous = result[-1] if result else None
        spec = parse(part, previous, context)
        if previous and previous[:2] in (("web", "chrome"), ("web", "youtube_home")):
            continued = re.fullmatch(r"(?:busca(?:me)?|busque|buscar|busqua)\s+(.+)", fold(part))
            if continued and (spec is None or
                              (previous[1] == "youtube_home" and spec[:2] == ("web", "newspaper"))):
                destination = "youtube" if previous[1] == "youtube_home" else "search"
                spec = ("web", destination, (part[continued.start(1):].strip(),), False)
        if spec is None:
            raise ValueError(f"No reconozco este paso: «{part}». La cadena quedó sin iniciar.")
        if result and result[-1][:2] in (("web", "chrome"), ("web", "youtube_home")) and spec[:2] in (
                ("web", "youtube"), ("web", "search"), ("web", "newspaper"), ("web", "youtube_home")):
            if result[-1][1] == "youtube_home" and spec[1] == "search":
                spec = ("web", "youtube", *spec[2:])
            result.pop()
        result.append(spec)
    return result


def execute(job):
    from nimbo_permisos import require_job
    require_job(job)
    agent, action, args, _, _ = job
    desktop = desktop_do(action,args)
    if desktop is not None: return desktop
    if agent == "audit":
        if action == "eventos":
            # Summarize known signatures, never forward journal text to an LLM.
            import json,collections,datetime
            raw=run(["journalctl","-b","-p","err","--no-pager","-n","300","--output=json","--output-fields=MESSAGE,_COMM,COREDUMP_COMM"])
            hits=collections.Counter()
            last={}
            for line in raw.splitlines():
                entry=json.loads(line)
                msg=str(entry.get("MESSAGE",""))
                crash=re.search(r"Process \d+ \(([a-zA-Z0-9._-]{1,48})\).*dumped core",msg)
                if entry.get("_COMM","").startswith("systemd-coredum") and entry.get("COREDUMP_COMM"):
                    label="Cierre de "+entry["COREDUMP_COMM"][:48]
                elif crash: label="Cierre de "+crash[1]
                elif "HC died" in msg: label="Controlador USB sin respuesta"
                elif "Failed to start" in msg: label="Fallo de inicio de servicio"
                elif "Out of memory" in msg: label="Memoria agotada"
                elif "multicast RX registrations" in msg: label="Aviso del controlador Wi-Fi"
                elif "Ignoring duplicate name" in msg: label="Registro D-Bus duplicado"
                else: continue
                hits[label]+=1
                last[label]=datetime.datetime.fromtimestamp(int(entry["__REALTIME_TIMESTAMP"])/1e6).strftime("%d/%m %H:%M")
            rows=[f"{last[k]} · {k} ×{hits[k]}" for k in hits]
            return "Histórico del arranque · hasta 300 errores, solo categorías conocidas. Para el estado actual pide servicios fallidos.\n"+("\n".join(rows[-12:]) or "Sin coincidencias.")
        if action == "fallos":
            import subprocess
            reports=[]
            for label,flag in (("Sistema",[]),("Sesión",["--user"])):
                r=subprocess.run(["systemctl",*flag,"--failed","--plain","--no-legend","--no-pager"],capture_output=True,text=True,timeout=6,check=True)
                reports.append(label + ": " + (", ".join(x.split()[0] for x in r.stdout.splitlines() if x.strip()) or "sin fallos"))
            return "\n".join(reports)
        if action == "memoria":
            import os
            sums={}
            for line in run(["ps","-u",str(os.getuid()),"-o","rss=,comm="]).splitlines():
                n,name=line.strip().split(None,1)
                sums[name]=sums.get(name,0)+int(n)
            return "RSS agrupado (incluye memoria compartida) · " + " · ".join(f"{k} {v//1024} MiB" for k,v in sorted(sums.items(),key=lambda x:-x[1])[:6])
        if action == "pantallas":
            import json
            data=json.loads(run(["kscreen-doctor","-j"]))
            return " · ".join(f"{o['name']} {o['size']['width']}×{o['size']['height']}" for o in data["outputs"] if o["enabled"]) or "Sin salidas activas"
        if action == "proyectos":
            root=Path.home()/"Documents/Taller/Proyectos"
            folders=sorted((p for p in root.iterdir() if not p.is_symlink() and p.is_dir()),key=lambda p:p.stat().st_mtime,reverse=True)
            return "Proyectos por fecha de carpeta · " + (" · ".join(p.name for p in folders[:8]) or "ninguno")
        raise ValueError("Consulta de Lupa desconocida")
    if action == "taller_project":
        return create_and_test(*args)
    if action == "taller_git":
        folder = scoped(args[0])
        git = ["/usr/bin/git", "--no-optional-locks", "-c", "core.fsmonitor=false", "-C", str(folder)]
        root = scoped(run([*git, "rev-parse", "--show-toplevel"], timeout=7))
        return run([*git, "-C", str(root), "status", "--short", "--branch", "--untracked-files=no"], timeout=12)[:950]
    if action == "taller_mesa":
        return run([sys.executable, str(PLUS / "mesas.py"), *args], timeout=16)
    if action == "taller_scene":
        return run([sys.executable, str(PLUS / "workspace.py"), "scene", *args], timeout=20)
    if action == "taller_desktop":
        run([sys.executable, str(PLUS / "workspace.py"), "desk", *args], timeout=15)
        return f"KWin recibió el cambio al escritorio {args[-1]}."
    if action == "taller_move":
        run([sys.executable, str(PLUS / "workspace.py"), "move", *args], timeout=15)
        return f"KWin recibió la solicitud de mover la ventana al escritorio {args[-1]}."
    if action == "taller_health":
        return run([sys.executable, str(PLUS / "health.py"), "--texto"], timeout=14)
    if action == "taller_search":
        return run([sys.executable, str(PLUS / "archive.py"), "--buscar", *args], timeout=22)
    if action == "taller_extract":
        safe = str(scoped(args[0]))
        return run([sys.executable, str(PLUS / "archive.py"), "--extraer", safe], timeout=70)
    return core_execute(job)
