#!/usr/bin/env python3
"""On-demand desktop voice companion, with ephemeral conversations and cancellable streaming."""
import argparse
from array import array
import json
import os
import queue
import re
import secrets
import select
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import wave
import unicodedata
from pathlib import Path

from PyQt6.QtCore import QObject, QRect, QSettings, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QIcon, QKeySequence, QShortcut
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import (QApplication, QCheckBox, QComboBox, QHBoxLayout, QLabel,
                             QFileDialog, QLineEdit, QMainWindow, QPushButton, QScrollArea, QTextBrowser, QVBoxLayout, QWidget)

from planificador import PLAN_PROMPT, PLAN_SCHEMA, START_WORK, commands_from_plan, complete_explicit_steps, plan_request
from forja import CALCULATOR, PRESUPUESTO, check_source, project_request
from forja_studio import parse_request as studio_request

HOME = Path.home()
RUNTIME = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
ASSETS = HOME / ".local/share/neon-jarvis"
SOCKET = RUNTIME / "taller-agentes.sock"
VOICE_SOCKET = RUNTIME / "taller-voz.sock"
PIPER = ASSETS / "venv/bin/piper"
MODELS = {
    "codex": ("Codex · ChatGPT", "", 0),
    "claude": ("Claude", "", 0),
    "claude:opus": ("Claude Opus", "", 0),
    "claude:sonnet": ("Claude Sonnet", "", 0),
    "claude:haiku": ("Claude Haiku", "", 0),
    "gemma4e2": ("Gemma 4 E2B", "gemma-4-E2B-it-Q4_0.gguf", 3100),
    "lfm3": ("LFM3 1.7B · Texto", "LFM3-1.7B-Q4_K_M.gguf", 1400),
    "qwen2": ("Qwen 2B · Rápido", "Qwen3.5-2B-Q4_K_M.gguf", 1400),
    "qwen4": ("Qwen 3.5 · 4B", "Qwen3.5-4B-Q4_K_M.gguf", 2780),
}
VOICES = {
    "cobre": ("Índigo · Grave", "es_ES-sharvard-medium.onnx", "0", "1.06"),
    "arcilla": ("Brisa · Serena", "es_ES-sharvard-medium.onnx", "1", "1.03"),
    "original": ("Voz anterior", "es_ES-davefx-medium.onnx", "0", "1.0"),
    "lola": ("Lola · Natural", "", "", ""),
    "rafael": ("Rafael · Natural", "", "", ""),
}
def voice_ready(key):
    """¿Está puesta esa voz? Las naturales se descargan aparte (Ágora, «Sin internet»)."""
    import voz_natural
    return voz_natural.ready(key) if key in voz_natural.VOICES else (ASSETS / "voices" / VOICES[key][1]).exists()
GREETING = "Hola, David. Soy Ágora. ¿Qué hacemos hoy?"
IDENTITY = (
    "Soy Ágora, tu asistente del PC con Codex. Puedes conversar conmigo por escrito o por voz "
    "y encargarme cosas en este ordenador. El Centro de agentes es el tablero donde ves "
    "qué agente trabaja y el resultado de cada tarea."
)
CAPABILITIES = (
    "Puedo guardar preferencias si activas la memoria, aprender rutinas, contrastar fuentes públicas, llevar calendario editorial y abrir Potencia externa con aprobación por consulta. "
    "Puedo preparar posts de LinkedIn o Instagram con portada y etiquetas, abrir su revisión y publicar solo con autorización y API configurada. También puedo preparar ejemplos de PowerShell 7 aislados y formularios HTTPS con campos indicados, sin enviarlos. "
    "Puedo reproducir el primer vídeo en YouTube, crear gráficas con datos, esquemas, comparativas e informes PDF, e ilustraciones y clips vectoriales de montaña o ciudad. "
    "Di «mira la pantalla» o «qué ves» y te describo lo que hay en ella con Codex, bajo petición y con los permisos de pantalla y nube activados. "
    "Con Encargos puedo controlar aplicaciones con accesibilidad, leer controles reales, actuar y verificar; algunos controles requieren el portal de KDE. Puedo ayudarte a mover el puntero, pulsar y escribir con el botón Pantalla y tu permiso. Puedo abrir aplicaciones, cambiar el brillo y el volumen por porcentaje, leer la batería, abrir Chrome, buscar en YouTube o en la web, leer documentos de las carpetas "
    "configuradas, consultar el Wi-Fi o el disco, controlar la reproducción, gestionar "
    "contenedores y mover ventanas o recuperar mesas. Código crea y modifica proyectos de varios archivos "
    "en tu carpeta de proyectos. Lupa revisa fallos, pantallas, consumo y proyectos. Di «parte de Ágora» para una revisión. Algunas acciones requieren tu "
    "confirmación. Di «prepara un encargo» y tu objetivo para que convierta la petición "
    "en pasos que puedes revisar en Actividad. Puedes pedir un encargo largo a Hermes desde Encargos y seguir conversando mientras trabaja."
)
PROMPT = (
    f"{IDENTITY} {CAPABILITIES} Habla en español natural. Sigue el hilo, adapta el detalle a la pregunta y usa ejemplos concretos. "
    "Al presentarte, usa el nombre Ágora. Describe solo las funciones indicadas. "
    "Las órdenes reconocidas se ejecutan mediante los agentes de Ágora. "
    "Jamás simules que preparaste o ejecutaste un encargo. Si no reconoces una petición de trabajo, "
    "explica cómo pedirla a Código o con «prepara un encargo». Evita Markdown en las respuestas habladas. "
    "Si te piden una gráfica, esquema, informe, imagen o vídeo y no se ha generado ya en esta respuesta, "
    "no digas que no puedes: indica que lo pidan con «crea un/una [gráfica/esquema/informe/imagen/vídeo] de…» "
    "para que lo haga el agente correspondiente. Si te preguntan por subir o mostrar una imagen suya, entonces sí "
    "aclara que esta ventana solo recibe texto y voz."
)


VISION = re.compile(
    r"^[¿ ]*(?:(?:oye[, ]+)?nimbo[, ]+)?(?:mira la pantalla|mira esto|(?:dime )?qu[eé] ves(?: en la pantalla)?|"
    r"describe la pantalla|qu[eé] hay en (?:la )?pantalla)\b[:,.!?]*\s*(.*)$", re.I)


def calculo_reciente(text,history):
    import csv
    from decimal import Decimal
    q=''.join(c for c in unicodedata.normalize("NFD",text.casefold()) if not unicodedata.combining(c))
    if not re.match(r'^[¿ ]*(?:cual|que|cuanto|dime|ordena|quien|donde|y |suma|calcula)',q):return
    if not re.search(r'barat|cara\b|caro\b|maxim|minim|menor|mayor|diferencia|total|suma|promedio|media\b|ordena|ahorr',q) or re.search(r'\d',q):return
    root=HOME/'Documents/Taller/Proyectos'
    if not history or not (history[-1]["content"].startswith(("Guardado en ","En tu última gráfica","De menor a mayor,")) or re.search(r'comparativa|grafica|esos datos',q)):return
    if re.search(r'\b(entre|del mundo|internet|historia|google|planeta|europa|espana)\b',q):return
    for m in reversed(history):
        if m['role']!='assistant' or not m['content'].startswith('Guardado en '):continue
        path=Path(m['content'].removeprefix('Guardado en ')).parent/'datos.csv'
        if path.parent.parent!=root or not re.fullmatch(r'(?:Nimbo|Ágora) (?:comparativa|grafica|grafico) \d{8}-\d{6} [a-f0-9]{5}',path.parent.name):return
        try:
            if path.resolve()!=path or path.stat().st_size>4096:return
            with path.open() as f:
                items=sorted([(Decimal(r['Valor']),r['Etiqueta']) for r in csv.DictReader(f)])
        except Exception:return
        if not items or not all(v.is_finite() and 0<=v<=10**9 for v,n in items):return
        def fmt(x):return format(x,'.3f').rstrip('0').rstrip('.').replace('.',',')
        lo,hi=items[0][0],items[-1][0]
        total=sum(v for v,n in items)
        def names(v):return ' y '.join(n for x,n in items if x==v)
        prefix='En tu última gráfica o comparativa, '
        if 'ordena' in q:return 'De menor a mayor, '+', '.join(n+' '+fmt(v) for v,n in items)+'.'
        if 'promedio' in q or 'media' in q:return prefix+'la media es '+fmt(total/len(items))+'.'
        if 'total' in q or 'suma' in q:return prefix+'la suma es '+fmt(total)+'.'
        if hi==lo:return prefix+'todos los valores son '+fmt(lo)+'.'
        return prefix+f'el mínimo corresponde a {names(lo)} ({fmt(lo)}) y el máximo a {names(hi)} ({fmt(hi)}). La diferencia es {fmt(hi-lo)}.'


def describe_taller(text, model):
    plain = "".join(char for char in unicodedata.normalize("NFD", text.casefold())
                    if not unicodedata.combining(char))
    plain = " ".join(re.sub(r"[¿?¡!,.;:]", " ", plain).split())
    plain = re.sub(r"^(?:(?:oye|taller|nimbo) |(?:me )?puedes decir |(?:me )?podrias decir |dime )+", "", plain)
    if model=='hybrid:auto' and re.fullmatch(r'(?:que|cual es el) modelo (?:eres|usas|utilizas|hay|estas usando)',plain):
        return 'Uso el núcleo local Qwen 3.5 2B para lo cotidiano y OpenRouter gratuito para los encargos complejos.'
    if re.fullmatch(r"(?:que|cual es el) modelo (?:eres|usas|utilizas|hay|estas usando)", plain):
        if model.startswith("cloud:"):
            parts = model.split(":", 2)
            label = "elegido automáticamente según la tarea" if parts[1] == "auto" else f"{parts[1]} · {parts[2]}"
            return f"Para esta conversación tienes seleccionado un modelo en la nube ({label}), con el motor local de respaldo. Los encargos pasan por los agentes de Ágora."
        return f"Para esta conversación tienes seleccionado {MODELS[model][0]}. Los encargos pasan por los agentes de Ágora."
    identity = r"(?:quien eres|que eres|como te llamas|que es nimbo)"
    abilities = (r"(?:de que eres capaz|que (?:sabes|puedes) hacer|que puedes hacer por mi|"
                 r"cuales son tus (?:funciones|poderes|herramientas)|que poderes tiene (?:el )?(?:taller|nimbo)|"
                 r"que puede hacer (?:el )?(?:taller|nimbo)|que herramientas tienes|tienes herramientas|"
                 r"que diferencia hay entre (?:tu|la voz) y el centro de agentes)")
    if re.fullmatch(rf"(?:{identity}|{abilities})(?: y (?:{identity}|{abilities}))?", plain):
        return f"{IDENTITY} {CAPABILITIES}"
    return None


def send_agent(payload):
    with socket.socket(socket.AF_UNIX) as conn:
        conn.settimeout(4)
        conn.connect(str(SOCKET))
        conn.sendall(json.dumps(payload, ensure_ascii=False).encode() + b"\n")
        return json.loads(conn.makefile("rb").readline(65536))


def plan_decision(text, pending):
    plain = " ".join(re.sub(r"[¿?¡!,.;:]", " ", text.casefold()).split())
    if pending and re.fullmatch(r"(?:sí|si)(?: (?:sí|si))?", plain):
        return "confirma"
    decision = re.fullmatch(r"(?:sí |si )?(confirma|confirmo|autorizo|autoriza|cancela|cancelo|adelante|dale|hazlo)(?: (?:el |este |ese )?encargo)?", plain)
    if not decision or (not pending and "encargo" not in plain.split()):
        return None
    return "cancela" if decision[1].startswith("cancel") else "confirma"


def spoken_text(text):
    text = re.sub(r"```.*?(?:```|$)", " ", text, flags=re.S)
    text = re.sub(r"!?\[([^]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"^\s*(?:#{1,6}\s+|[-+]\s+|>\s*)", "", text, flags=re.M)
    text = re.sub(r"(?<=\d)\s*\*\s*(?=\d)", " por ", text)
    text = re.sub(r"[\x60*~_]", "", text)
    return " ".join(text.split())


def with_preview(message):
    """Si el mensaje acaba en una ruta de Forja con una vista previa (vista.png) al lado, la incluye en el chat."""
    if not isinstance(message, str) or "Guardado en " not in message:
        return message
    path = Path(message.rsplit("Guardado en ", 1)[-1].strip())
    preview = path if path.suffix == ".png" else path.with_name("vista.png")
    root = HOME / "Documents/Taller/Proyectos"
    try:
        if preview.parent.parent.resolve() != root.resolve() or not preview.is_file() or preview.stat().st_size > 4_000_000:
            return message
    except OSError:
        return message
    return message + "\n\n![vista](<file://" + str(preview) + ">)"


def active_context():
    explicit = os.environ.get("TALLER_WINDOW_ID")
    if explicit:
        return explicit
    try:
        from mesas import context
        return context() or "no-context"
    except Exception:
        return "no-context"


def preferred_model(requested=None):
    return 'codex'


def available_mib():
    line = next(line for line in Path("/proc/meminfo").read_text().splitlines() if line.startswith("MemAvailable:"))
    return int(line.split()[1]) // 1024


class Cancelled(Exception):
    pass


class Signals(QObject):
    status = pyqtSignal(str)
    transcript = pyqtSignal(str)
    piece = pyqtSignal(str)
    finished = pyqtSignal()
    error = pyqtSignal(str)


class Engine:
    def __init__(self, signals):
        self.signals = signals
        self.pending_plan = None
        self.stop_event = threading.Event()
        self.processes = set()
        self.lock = threading.Lock()
        self.history = []
        self.server = None
        self.size = None
        self.port = None
        self.key = secrets.token_hex(18)
        self.speech = queue.Queue()

    def check(self):
        if getattr(self,'permission_cloud',False):
            from nimbo_permisos import require
            require('nube','Respuesta externa en curso')
        if self.stop_event.is_set():
            raise Cancelled

    @staticmethod
    def terminate(process):
        if process and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()

    def interrupt(self, unload=False):
        self.stop_event.set()
        with self.lock:
            for process in tuple(self.processes):
                if process.poll() is None:
                    process.terminate()
            if unload and self.server and self.server.poll() is None:
                self.server.terminate()

    def start(self, command, **kwargs):
        self.check()
        process = subprocess.Popen(command, stderr=subprocess.DEVNULL, **kwargs)
        with self.lock:
            self.processes.add(process)
            if self.stop_event.is_set():
                process.terminate()
        return process

    def forget_process(self, process):
        self.terminate(process)
        with self.lock:
            self.processes.discard(process)

    def capture(self):
        from nimbo_permisos import require
        require('microfono','Escuchar una petición')
        self.signals.status.emit("Escuchando… Habla y haz una pausa.")
        proc = self.start(["pw-record", "--raw", "--rate", "16000", "--channels", "1",
                           "--format", "s16", "-"], stdout=subprocess.PIPE)
        try:
            frame = 640
            pending = bytearray()
            preroll = bytearray()
            speech = bytearray()
            voiced = 0
            quiet = 0
            heard = False
            until = time.monotonic() + getattr(self,"capture_timeout",12)
            while time.monotonic() < until:
                require('microfono','Escucha en curso')
                self.check()
                if not select.select([proc.stdout], [], [], 0.10)[0]:
                    continue
                piece = os.read(proc.stdout.fileno(), 4096)
                if not piece:
                    break
                pending.extend(piece)
                while len(pending) >= frame:
                    chunk = pending[:frame]
                    del pending[:frame]
                    loud = sum(sample * sample for sample in array("h", chunk)) >= 300 * 300 * (frame // 2)
                    if not heard:
                        preroll.extend(chunk)
                        del preroll[:-frame * 16]
                        voiced = voiced + 1 if loud else max(0, voiced - 1)
                        if voiced >= 4:
                            heard = True
                            speech.extend(preroll)
                    else:
                        speech.extend(chunk)
                        quiet = 0 if loud else quiet + 1
                        if quiet >= 45:
                            return bytes(speech)
            return bytes(speech)
        finally:
            self.forget_process(proc)

    def transcribe(self):
        pcm = self.capture()
        self.check()
        if len(pcm) < 8000:
            raise ValueError("No detecté voz. Prueba acercándote al micrófono.")
        self.signals.status.emit("Pasando voz a texto…")
        with tempfile.TemporaryDirectory(prefix="taller-voz-", dir=RUNTIME) as directory:
            filename = Path(directory) / "orden.wav"
            with wave.open(str(filename), "wb") as track:
                track.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
                track.writeframes(pcm)
            proc = self.start([str(HOME / ".local/bin/whisper-cli"), "-m", str(ASSETS / "models/ggml-small.bin"),
                               "-f", str(filename), "-l", "es", "-t", "4", "-nt", "-np"],
                              stdout=subprocess.PIPE)
            try:
                raw, _ = proc.communicate(timeout=80)
                self.check()
                if proc.returncode:
                    raise RuntimeError("Whisper no pudo transcribir el audio.")
            finally:
                self.forget_process(proc)
        text = re.sub(r"^\[[^]]+\]\s*", "", raw.decode(errors="replace").strip())
        if not text:
            raise ValueError("La transcripción está vacía.")
        return text

    def load_model(self,size):
        from nimbo_largo import ModelProxy
        from nimbo_routing import selected
        route=getattr(self,'route',None) or selected()
        if route!='codex' and not str(route).startswith(('cloud:','claude')):route='codex'
        if getattr(self,'_remote_proxy',None) and self._remote_proxy.poll() is None and self.size==route:return
        self.terminate(self.server)
        self.key=secrets.token_urlsafe(24)
        self._remote_proxy=ModelProxy(route,self.key,self.signals.status.emit);self.server=self._remote_proxy
        self.port=self._remote_proxy.server.server_address[1];self.size='codex'

    def request(self, parameters):
        return urllib.request.Request(
            f"http://127.0.0.1:{self.port}/v1/chat/completions",
            data=json.dumps(parameters).encode(),
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
        )

    def cloud_answer(self, text, size):
        from nimbo_routing import cloud_answer
        yield from cloud_answer(self,text,size)

    def answer(self,text,size):
        from nimbo_routing import full_session
        if full_session(size):
            from nimbo_agente import answer
            yield from answer(self,text,size,getattr(self,'slot','voz'),getattr(self,'files',()),getattr(self,'context',''))
            return
        if size in ('codex','local:active','hybrid:auto','qwen2','qwen4','gemma4e2','lfm3'):
            from nimbo_codex import answer
            yield from answer(self,text)
            return
        if str(size).startswith('claude'):
            from nimbo_claude import answer
            yield from answer(self,text,size)
            return
        if size=='hybrid:auto':
            complex_task=len(text)>360 or re.search(r'compara|analiza|planifica|razona|investiga|detallad|arquitectura|c[oó]digo|programa|proyecto',text,re.I)
            if complex_task:
                self.signals.status.emit('Encargo complejo · OpenRouter')
                yield from self.cloud_answer(text,'cloud:auto')
                return
            size='qwen2'
        if size.startswith("cloud:"):
            yield from self.cloud_answer(text, size)
            return
        self.load_model(size)
        self.signals.status.emit(f"Generando en local · {MODELS[self.size][0]}")
        history_limit = 4 if size == "gemma4e2" else 6
        import motor
        requested = [{"role": "system", "content": PROMPT+motor.context()}, *self.history[-history_limit:], {"role": "user", "content": text}]
        while len(requested)>2 and sum(len(m["content"]) for m in requested)>7100:
            del requested[1:3]
        chunks = []
        for attempt in range(2):
            reason = None
            request = self.request({"messages": requested, "stream": True, "max_tokens": 520, "temperature": 0.45})
            with urllib.request.urlopen(request, timeout=100) as response:
                for line in response:
                    self.check()
                    if not line.startswith(b"data:") or b"[DONE]" in line:
                        continue
                    choices = json.loads(line[5:]).get("choices", [])
                    if choices:
                        reason = choices[0].get("finish_reason") or reason
                        piece = choices[0].get("delta", {}).get("content")
                        if piece:
                            chunks.append(piece)
                            yield piece
            if reason != "length":
                return
            if attempt == 0:
                requested.extend([{"role": "assistant", "content": "".join(chunks)},
                                  {"role": "user", "content": "Continúa exactamente donde se cortó, sin repetir."}])
        yield "\n\nLa respuesta alcanzó el límite de esta conversación."

    def plan(self, goal):
        if not goal or len(goal) > 720:
            raise ValueError("Describe qué quieres conseguir en una o dos frases tras «prepara un encargo».")
        if goal.strip(" .!?").casefold() in {"puesta a punto", "puesta a punto del taller", "prepara mi jornada"}:
            return START_WORK
        model = preferred_model()
        running_gemma = self.size == model and self.server and self.server.poll() is None
        if not running_gemma and available_mib() < MODELS[model][2]:
            model = "qwen2"
        self.load_model(model)
        model = self.size
        self.signals.status.emit("Preparando los pasos · motor remoto seleccionado")
        request = self.request({
            "messages": [{"role": "system", "content": PLAN_PROMPT}, {"role": "user", "content": goal}],
            "max_tokens": 450, "temperature": 0,
            "response_format": {"type": "json_schema", "json_schema": {"name": "encargo", "schema": PLAN_SCHEMA}},
        })
        with urllib.request.urlopen(request, timeout=100) as response:
            result = json.load(response)["choices"][0]["message"]["content"]
        self.check()
        return complete_explicit_steps(goal, commands_from_plan(json.loads(result)))

    def project_code(self, project, size=None):
        goal, language = project.goal, project.language
        if (language == "python" and re.search(r"\bcalculadora\b", goal, re.I)
                and not re.search(r"\b(?:cient[íi]fica|gr[áa]fica|historial)\b", goal, re.I)):
            return CALCULATOR, "calculadora"
        if language == "python" and re.search(r"\b(?:presupuestos?|proveedores?)\b", goal, re.I) and (
                project.inputs or re.search(r"\bcompar", goal, re.I)):
            return PRESUPUESTO, "presupuesto"
        size = preferred_model(size)
        self.load_model(size)
        self.signals.status.emit("Código está preparando el script…")
        instructions = (
            f"Escribe un script completo de consola en {language}, de hasta 85 líneas, usando cálculo, "
            "texto y biblioteca estándar. Al ejecutarlo sin argumentos muestra una demostración y "
            "termina. No uses input, archivos, red, terminal, módulos externos ni interfaz gráfica. "
            "Devuelve solo el código. Ejecútalo mentalmente y acaba todas las funciones y llaves."
        )
        for attempt in range(2):
            request = self.request({
                "messages": [{"role": "system", "content": instructions + (" Usa máximo 45 líneas." if attempt else "")},
                             {"role": "user", "content": goal[:1400]}],
                "max_tokens": 1600, "temperature": 0.1,
            })
            with urllib.request.urlopen(request, timeout=125) as response:
                result = json.load(response)["choices"][0]
            self.check()
            if result.get("finish_reason") == "length":
                continue
            source = (result.get("message", {}).get("content") or "").strip()
            fenced = re.fullmatch(r"```(?:python|py|javascript|js|lua)?\s*\n(.*?)\n```", source, re.I | re.S)
            try:
                return check_source(fenced[1] if fenced else source, language), language
            except ValueError:
                if attempt:
                    raise
        raise ValueError("El script quedó incompleto. Pide una versión más acotada para generar y probar el código entero.")

    def speak_loop(self, voice):
        natural = voice in ('lola', 'rafael') and voice_ready(voice)
        _, filename, speaker, speed = VOICES['cobre'] if voice in ('lola', 'rafael') else VOICES.get(voice) or VOICES['cobre']
        model = ASSETS / "voices" / filename
        while True:
            text = self.speech.get()
            if text is None:
                return
            text = spoken_text(text)
            if not text:
                continue
            if self.stop_event.is_set():
                continue
            with tempfile.TemporaryDirectory(prefix="taller-piper-", dir=RUNTIME) as directory:
                output = Path(directory) / "speech.wav"
                proc = None
                try:
                    if natural:
                        from voz_natural import hablante
                        natural = hablante.write(text, output, voice, 25, self.stop_event.is_set) > 0 or self.stop_event.is_set()
                    if not output.exists() and not self.stop_event.is_set():      # la de siempre, o si la natural falla
                        proc = self.start([str(PIPER), "-m", str(model), "-s", speaker, "--length-scale", speed, "-f", str(output)],
                                          stdin=subprocess.PIPE, stdout=subprocess.DEVNULL)
                        proc.communicate(input=text.encode(), timeout=14)
                        self.forget_process(proc)
                        proc = None
                    if output.exists():
                        try:
                            from labios import play
                            play(output,self.stop_event,text,getattr(self,"minimized",None))
                        except Exception:
                            if not self.stop_event.is_set():
                                proc = self.start(["pw-play", str(output)], stdout=subprocess.DEVNULL)
                                proc.wait(timeout=35)
                except (Cancelled, OSError, subprocess.SubprocessError):
                    pass
                finally:
                    if proc:
                        self.forget_process(proc)

    def preview_voice(self, voice):
        self.speech = queue.Queue()
        self.speech.put(GREETING)
        self.speech.put(None)
        try:
            self.speak_loop(voice)
        finally:
            self.signals.finished.emit()

    def process(self, text, size, speak, window, voice):
        self.speech = queue.Queue()
        speaker = threading.Thread(target=self.speak_loop, args=(voice,), daemon=True)
        speaker.start()
        buffered = ""
        markdown = ""
        code_block = False
        whole = []

        def display(piece):
            nonlocal buffered, markdown, code_block
            self.check()
            whole.append(piece)
            self.signals.piece.emit(piece)
            if speak:
                markdown += piece
                while "```" in markdown:
                    before, markdown = markdown.split("```", 1)
                    if not code_block:
                        buffered += before
                    code_block = not code_block
                safe = markdown.rstrip("`")
                if not code_block:
                    buffered += safe
                markdown = markdown[len(safe):]
                if re.search(r"[.!?;]\s*$", buffered) and len(buffered) >= 24:
                    self.speech.put(buffered.strip())
                    buffered = ""
                elif len(buffered) >= 150:
                    boundary = buffered.rfind(" ", 0, 150)
                    if boundary > 20:
                        self.speech.put(buffered[:boundary].strip())
                        buffered = buffered[boundary:].lstrip()

        try:
            if text is None:
                text = self.transcribe()
            from voz_mascota import stop_words,PAUSED,clear_bubble
            if stop_words(text):
                self.interrupt(unload=True);clear_bubble();subprocess.Popen(['systemctl','--user','stop','nimbo-voz.service'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);return
            self.signals.transcript.emit(text)
            from nimbo_routing import full_session,quick
            # Con Codex o Claude la conversación tiene herramientas propias: solo las órdenes exactas van por el atajo.
            direct = full_session(size) and not quick(text) and not plan_decision(text,self.pending_plan)
            description = None if direct or re.match(r"^(?:(?:oye[, ]+)?nimbo[, ]+)?(?:memoria|qu[eé] recuerdas|aprende|recuerda|consulta en la nube|investiga a fondo|contrasta fuentes)",text,re.I) else describe_taller(text,size)
            if description:
                self.signals.piece.emit(description)
                if speak:
                    self.speech.put(description)
                self.history.extend([{"role": "user", "content": text},
                                     {"role": "assistant", "content": description}])
                self.history[:] = self.history[-8:]
                return
            mirada = None if direct else VISION.match(text)
            if mirada:
                self.signals.status.emit("Mirando la pantalla…")
                try:
                    import vision
                    reply = vision.describe(mirada[1].strip(), self)
                except Exception as error:
                    raise ValueError(f"No pude mirar la pantalla: {error}") from error
                self.signals.piece.emit(reply)
                if speak:
                    self.speech.put(reply[:600])
                self.history.extend([{"role": "user", "content": text},
                                     {"role": "assistant", "content": reply[:650]}])
                self.history[:] = self.history[-8:]
                return
            if re.match(r"^(?:(?:oye[, ]+)?nimbo[, ]+)?(?:contrasta fuentes|lee estas fuentes|sube|publica|escribe|redacta|en pantalla|pantalla|modo visual|control visual|haz|genera|crea|prepara|dibuja|diseña)",text,re.I) or studio_request(text) or project_request(text) or plan_request(text) is not None or re.match(r"^(comprueba|revisa|consulta|busca|abre|mira|averigua|ens[eé]ñame|mu[eé]strame|lista|ponme|investiga)\b",text,re.I):
                self.terminate(self.server)
            decision = plan_decision(text, self.pending_plan)
            if decision:
                if not self.pending_plan:
                    raise ValueError("En esta conversación no hay un encargo preparado. En la Mesa puedes revisar las tareas por número.")
                text = f"{decision} tarea {self.pending_plan}"
            api = {"handled": False} if direct else send_agent({"text": text, "window": window, "model": size})
            if decision or re.fullmatch(r"(?:confirma|confirmo|autorizo|autoriza|cancela|cancelo) (?:(?:la )?tarea )?#?"
                                       + re.escape(self.pending_plan or "") + r"[.!?]?", text.casefold()):
                self.pending_plan = None
            if api["handled"]:
                reply = api["message"]
                self.signals.piece.emit(with_preview(reply))
                approval = re.match(r"Confirma o cancela la tarea (\d+)\.", reply)
                if approval:
                    self.pending_plan = approval[1]
                task_label = re.match(r"(?:(?:\w+ )?recibió la tarea|Cadena|Tarea)\s+(\d+)", reply)
                waiting = "+ Hermes; sigue los pasos" not in reply and bool(task_label) and ("recibió la tarea" in reply or
                          reply.startswith("Cadena ") or "preparando propuesta" in reply or " autorizada." in reply)
                if speak:
                    if waiting:
                        self.speech.put("Encargo en marcha.")
                    elif reply:
                        self.speech.put(reply[:420])
                if waiting:
                    self.signals.status.emit("En espera del resultado del agente…")
                    for _ in range(460):
                        self.check()
                        result = send_agent({"task": int(task_label[1])})
                        if result["done"]:
                            message = result.get("message", "")
                            if result.get("approval"):
                                self.pending_plan = str(result["approval"])
                            if result.get("preview"):
                                self.signals.piece.emit("\n" + message + "\n\n" + result["preview"])
                            else:
                                self.signals.piece.emit(with_preview("\n" + message))
                            if message and not result.get("approval") and not result.get("error"):
                                self.history.extend([{"role":"user","content":text},{"role":"assistant","content":message[:650]}])
                                self.history[:] = self.history[-8:]
                            if speak and message:
                                if result.get("approval"):
                                    steps = ". ".join(message.splitlines()[1:])
                                    self.speech.put(f"Propuesta para revisar. {steps}. Di «confirmo el encargo» o «cancelo el encargo».")
                                elif result.get("error"):
                                    self.speech.put("Hubo un fallo en el encargo. El diagnóstico está en pantalla.")
                                elif message.startswith("Reproducción verificada"):
                                    self.speech.put("Ya está sonando " + message.split(" · ")[1].split("[")[0][:85])
                                elif message.startswith("Borrador para revisar"):
                                    self.speech.put("Tienes el borrador listo para revisar. No se ha publicado.")
                                elif message.startswith("Guardado para revisión"):
                                    self.speech.put("He preparado el script para que lo revises antes de probarlo.")
                                elif "Guardado en " in message:
                                    self.speech.put("Listo. Guardado en Proyectos. Tienes la ruta en pantalla.")
                                elif "Comprobaciones registradas en" in message:
                                    spoken = "Código guardó la entrega. La ruta y las comprobaciones están en pantalla."
                                    if "Abrí la vista previa" in message:
                                        spoken += " Abrí la vista previa en el navegador."
                                    self.speech.put(spoken)
                                elif message.startswith("Guardé "):
                                    self.speech.put("Código guardó el proyecto y la prueba terminó bien. La ruta y el resultado están en pantalla.")
                                else:
                                    self.speech.put(message[:600] if len(message) < 650 else
                                                    "Encargo terminado. El resultado completo está en pantalla.")
                            break
                        self.stop_event.wait(.8)
                    else:
                        self.signals.piece.emit(f"\nLa tarea {task_label[1]} sigue pendiente. Consulta el Centro de agentes.")
                return
            exacto=None if direct else calculo_reciente(text,self.history)
            for piece in ([exacto] if exacto else self.answer(text, size)):
                display(piece)
            if speak and buffered.strip():
                self.speech.put(buffered.strip())
            if whole:
                self.history.extend([{"role": "user", "content": text},
                                     {"role": "assistant", "content": "".join(whole)}])
                self.history[:] = self.history[-8:]
        except Cancelled:
            pass
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            if not self.stop_event.is_set():
                self.signals.error.emit(str(error))
                if speak and isinstance(error, ValueError):
                    self.speech.put(str(error))
        finally:
            if getattr(self,'_remote_proxy',None):
                self._remote_proxy.close();self.server=None
            self.speech.put(None)
            speaker.join()
            self.signals.finished.emit()


from nimbo_visuales import RichBubble,VISUAL_PROMPT
PROMPT += VISUAL_PROMPT

class Chat(QScrollArea):
    def __init__(self):
        super().__init__()
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        body.setObjectName("chatBackground")
        self.rows = QVBoxLayout(body)
        self.rows.setContentsMargins(12, 12, 12, 12)
        self.rows.setSpacing(9)
        self.rows.addStretch()
        self.setWidget(body)
        self.messages = []
        self.reply = None

    def to_bottom(self):
        scrollbar = self.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        for _, label in self.messages:
            self.size_bubble(label)

    def size_bubble(self, label):
        limit = max(140, round(self.viewport().width() * .78))
        if isinstance(label, QTextBrowser):
            width = limit
            label.setFixedWidth(width)
            document = label.document()
            document.setTextWidth(width - 26)
            label.setFixedHeight(min(1600 if getattr(label,"visuals",[]) else 620, max(34, int(document.size().height()) + 18)))
        else:
            metrics = label.fontMetrics()
            widest = max((metrics.horizontalAdvance(line) for line in label.text().splitlines()), default=0)
            width = min(limit, max(70, widest + 30))
            bounds = metrics.boundingRect(QRect(0, 0, width - 28, 100000),
                                          Qt.TextFlag.TextWordWrap, label.text())
            label.setFixedSize(width, max(label.heightForWidth(width), bounds.height() + 22))
        row = label.parentWidget()
        sender = row.layout().itemAt(0).widget()
        row.setFixedHeight(sender.sizeHint().height() + row.layout().spacing() + label.height())

    def bubble(self, text, own):
        row = QWidget()
        row.setObjectName("bubbleRow")
        alignment = Qt.AlignmentFlag.AlignRight if own else Qt.AlignmentFlag.AlignLeft
        layout = QVBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)
        sender = QLabel("Tú" if own else "Ágora")
        sender.setObjectName("sender")
        layout.addWidget(sender, alignment=alignment)
        if own:
            label = QLabel(text)
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setWordWrap(True)
        else:
            label = RichBubble()
            label.setFrameShape(QTextBrowser.Shape.NoFrame)
            label.setOpenExternalLinks(True)
            label.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
            label.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            label.raw = text
            label.set_reply(text)
        label.setObjectName("ownBubble" if own else "tallerBubble")
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(label, alignment=alignment)
        self.size_bubble(label)
        self.rows.insertWidget(self.rows.count()-1, row)
        self.messages.append((row,label))
        if len(self.messages) > 80:
            old, _ = self.messages.pop(0)
            self.rows.removeWidget(old)
            old.deleteLater()
        QTimer.singleShot(0,self.to_bottom)
        return label

    def transcript(self, text):
        self.reply = None
        self.bubble(text, True)

    def append(self, text):
        if self.reply is None:
            self.reply = self.bubble(text, False)
            return
        scrollbar = self.verticalScrollBar()
        follow = scrollbar.maximum() - scrollbar.value() < 45
        self.reply.raw += text
        self.reply.set_reply(self.reply.raw)
        self.size_bubble(self.reply)
        if follow:
            QTimer.singleShot(0,self.to_bottom)

    def clear(self):
        self.reply = None
        for row, _ in self.messages:
            self.rows.removeWidget(row)
            row.deleteLater()
        self.messages.clear()


class Companion(QMainWindow):
    def __init__(self, target=""):
        super().__init__()
        self.target = target
        self.setWindowTitle("Ágora")
        self.setWindowIcon(QIcon.fromTheme("nimbo"))
        self.resize(660, 506)
        self.signals = Signals(self)
        self.engine = Engine(self.signals)
        self.engine.minimized = threading.Event()
        self.worker = None
        self.turn_voice = False
        self.closed = False
        self.interrupted = False
        self.resetting = False
        body = QWidget()
        self.setCentralWidget(body)
        layout = QVBoxLayout(body)
        heading = QHBoxLayout()
        title = QLabel("● Ágora")
        title.setObjectName("title")
        heading.addWidget(title)
        heading.addStretch(1)
        self.reset_button = QPushButton("＋ Nueva conversación")
        self.reset_button.setObjectName("ghost")
        self.reset_button.clicked.connect(self.reset_conversation)
        from PyQt6.QtWidgets import QMenu
        more = QPushButton("⚙")
        more.setObjectName("ghost")
        more.setToolTip("Más opciones de Ágora")
        menu = QMenu(more)
        menu.addAction("🖵  Pantalla compartida").triggered.connect(
            lambda: subprocess.Popen([sys.executable, str(Path(__file__).with_name("piloto.py"))], start_new_session=True))
        menu.addAction("☁  Potencia externa…").triggered.connect(
            lambda: subprocess.Popen([sys.executable, str(Path(__file__).with_name("nube.py"))], start_new_session=True))
        menu.addSeparator()
        for label, app in [("◎  Actividad y permisos", "taller-agentes"), ("◉  Órbita", "taller-rueda"),
                            ("❖  Guía de Ágora", "taller-cuaderno"), ("⌕  Localizar ventanas", "taller-localizar")]:
            menu.addAction(label).triggered.connect(lambda checked=False, a=app: subprocess.Popen(["gtk-launch", a + ".desktop"]))
        menu.addAction("La última respuesta de nube fue útil").triggered.connect(lambda:self.rate_cloud(True))
        menu.addAction("La última respuesta de nube fue incorrecta").triggered.connect(lambda:self.rate_cloud(False))
        more.setMenu(menu)
        heading.addWidget(more)
        heading.addWidget(self.reset_button)
        layout.addLayout(heading)

        model_card = QHBoxLayout()
        model_label = QLabel("Modelo")
        model_label.setObjectName("fieldLabel")
        model_card.addWidget(model_label)
        self.model = QComboBox()
        self.model.setObjectName("modelPicker")
        self.model.setToolTip("Modelo para la conversación. Los encargos a los agentes no dependen de esta elección.")
        self.model.addItem('Codex · tu cuenta ChatGPT','codex')
        from nimbo_claude import LABELS
        for key,name in LABELS.items():self.model.addItem(name,key)
        try:
            from nube import MODELS as CLOUD_MODELS
            if self.model.count():
                self.model.insertSeparator(self.model.count())
            self.model.addItem("☁ Automático · elige según la tarea", "cloud:auto")
            for provider, model_id in CLOUD_MODELS:
                if provider == "OpenRouter":
                    self.model.addItem(f"☁ {model_id}", f"cloud:{provider}:{model_id}")
        except ImportError:
            pass
        self.settings = QSettings("Taller", "Voz")
        if self.model.count():
            saved = self.settings.value("modelo", "gemma4e2")
            index = self.model.findData(saved)
            self.model.setCurrentIndex(index if index >= 0 else self.model.findData(preferred_model()))
            self.model.currentIndexChanged.connect(lambda: self.settings.setValue("modelo", self.model.currentData()))
        model_card.addWidget(self.model, 1)
        layout.addLayout(model_card)

        self.status = QLabel("Listo · escribe o pulsa Escuchar")
        self.status.setObjectName("status")
        layout.addWidget(self.status)
        self.chat = Chat()
        layout.addWidget(self.chat, 1)
        self.input = QLineEdit()
        self.input.setPlaceholderText("«Prepara un encargo: busco jazz y quiero revisar el wifi»")
        self.input.returnPressed.connect(self.typed)
        input_row = QHBoxLayout()
        input_row.addWidget(self.input, 1)
        attach = QPushButton("📎")
        attach.setObjectName("ghost")
        attach.setToolTip("Adjuntar CSV")
        attach.clicked.connect(self.attach_csv)
        input_row.addWidget(attach)
        self.plan_button = QPushButton("Preparar plan")
        self.plan_button.clicked.connect(self.prepare_typed)
        input_row.addWidget(self.plan_button)
        layout.addLayout(input_row)

        voice_card = QWidget()
        voice_card.setObjectName("voiceCard")
        tools = QHBoxLayout(voice_card)
        self.mic = QPushButton("🎙 Escuchar")
        self.mic.clicked.connect(self.listen)
        tools.addWidget(self.mic)
        self.stop = QPushButton("Interrumpir")
        self.stop.setObjectName("ghost")
        self.stop.clicked.connect(self.interrupt)
        tools.addWidget(self.stop)
        self.speak = QCheckBox("Voz")
        self.speak.setChecked(True)
        tools.addWidget(self.speak)
        self.continuous = QCheckBox("Seguir escuchando")
        tools.addWidget(self.continuous)
        tools.addStretch(1)
        tools.addWidget(QLabel("Timbre"))
        self.voice = QComboBox()
        for key, (title, filename, *_options) in VOICES.items():
            if voice_ready(key):
                self.voice.addItem(title, key)
        self.voice.setCurrentIndex(max(0, self.voice.findData(self.settings.value("timbre", "cobre"))))
        self.voice.currentIndexChanged.connect(lambda: self.settings.setValue("timbre", self.voice.currentData()))
        tools.addWidget(self.voice)
        self.preview_button = QPushButton("▶")
        self.preview_button.setObjectName("ghost")
        self.preview_button.setToolTip("Probar voz")
        self.preview_button.clicked.connect(self.preview)
        tools.addWidget(self.preview_button)
        layout.addWidget(voice_card)
        self.setStyleSheet("""
            QMainWindow, QWidget { background:#f4f9fd; color:#18344a; font-size:13px; }
            QLabel#title { font: bold 22px "Noto Sans"; color:#0b5f82; padding:4px 6px; }
            QLabel#fieldLabel { color:#4a6b85; font-weight:600; padding-left:2px; }
            QLabel#status { color:#577089; padding:2px 4px; }
            QLineEdit { background:#ffffff; border:1px solid #bcd7e8; border-radius:10px; padding:8px 10px; }
            QLineEdit:focus { border-color:#1f93b8; }
            QWidget#chatBackground { background:
                qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #ffffff, stop:1 #eef6fb); }
            QWidget#bubbleRow { background:transparent; }
            QScrollArea { border:1px solid #cfe4f0; border-radius:12px; background:#ffffff; }
            QLabel#sender { color:#5c7b92; padding:0 6px; font-size:11px; font-weight:600; }
            #ownBubble { background:#d7edf4; border:1px solid #a9d2e2; border-radius:14px; padding:9px 12px; }
            #tallerBubble { background:#ffffff; border:1px solid #cfe4f0; border-radius:14px; padding:9px 12px; }
            QWidget#voiceCard { background:#ffffff; border:1px solid #d7e8f2; border-radius:12px; }
            QComboBox#modelPicker { font-weight:600; }
            QPushButton { background:#e3f1f8; border:1px solid #7fb2cb; border-radius:10px; padding:7px 12px; }
            QPushButton:hover { background:#cdeaf4; border-color:#1f93b8; }
            QPushButton:disabled { color:#8fa6b8; border-color:#cfe4f0; background:#eef6fb; }
            QPushButton#ghost { background:transparent; border:1px solid transparent; color:#4a6b85; }
            QPushButton#ghost:hover { background:#e3f1f8; border-color:#bcd7e8; }
            QComboBox, QCheckBox { background:#ffffff; border:1px solid #bcd7e8; border-radius:9px; padding:5px 8px; }
            QCheckBox { border:none; background:transparent; padding:2px; }
            QComboBox:hover { border-color:#1f93b8; }
        """)
        self.signals.status.connect(self.status.setText)
        self.indicator=QTimer(self)
        self.indicator.timeout.connect(self.heartbeat)
        self.indicator.start(1700)
        self.signals.transcript.connect(lambda text: self.chat.transcript(text) if not self.resetting else None)
        self.signals.piece.connect(self.add)
        self.signals.error.connect(lambda text: self.chat.bubble(text, False) if not self.resetting else None)
        self.signals.finished.connect(self.finished)
        self.escape = QShortcut(QKeySequence("Esc"), self, activated=self.interrupt)
        from revelado import install
        install(self)
        base_reveal, base_conceal = self.reveal, self.conceal
        def reveal_with_engine():
            self.engine.minimized.clear()
            base_reveal()
        def conceal_with_engine():
            self.engine.minimized.set()
            base_conceal()
        self.reveal = reveal_with_engine
        self.conceal = conceal_with_engine

    def add(self, text):
        if not self.resetting:
            self.chat.append(text)

    def reset_conversation(self):
        if self.resetting:
            return
        self.resetting = True
        self.turn_voice = False
        self.reset_button.setEnabled(False)
        self.interrupt()
        self.input.clear()
        self.chat.clear()
        self.finish_reset()

    def finish_reset(self):
        if self.worker and self.worker.is_alive():
            QTimer.singleShot(60, self.finish_reset)
            return
        self.engine.history.clear()
        self.engine.pending_plan = None
        self.resetting = False
        self.reset_button.setEnabled(True)
        self.status.setText("Conversación nueva · escribe o pulsa Escuchar")
        self.input.setFocus()

    def rate_cloud(self,good):
        import rendimiento
        ok=rendimiento.feedback(getattr(self.engine,'last_cloud_id',None),good)
        self.status.setText('Valoración guardada para elegir mejor el modelo.' if ok else 'No hay una respuesta de nube en esta sesión para valorar.')

    def heartbeat(self):
        if not self.worker or not self.worker.is_alive():return
        from mirada import pulse
        hearing="escuch" in self.status.text().lower()
        pulse("voz","listen" if hearing else "work","Te escucho" if hearing else self.status.text()[:35])

    def start(self, text):
        if self.resetting or (self.worker and self.worker.is_alive()):
            return
        self.interrupted = False
        self.engine.stop_event.clear()
        self.turn_voice = text is None
        self.mic.setEnabled(False)
        self.preview_button.setEnabled(False)
        self.status.setText("Preparando el encargo…" if text else "Escuchando…")
        args = (text, self.model.currentData(), self.speak.isChecked(), self.target, self.voice.currentData())
        self.worker = threading.Thread(target=self.engine.process, args=args, daemon=True)
        self.worker.start()
        self.heartbeat()

    def preview(self):
        if self.resetting or (self.worker and self.worker.is_alive()):
            return
        self.interrupted = False
        self.turn_voice = False
        self.engine.stop_event.clear()
        self.mic.setEnabled(False)
        self.preview_button.setEnabled(False)
        self.status.setText("Probando el timbre…")
        self.worker = threading.Thread(target=self.engine.preview_voice, args=(self.voice.currentData(),), daemon=True)
        self.worker.start()

    def typed(self):
        text = self.input.text().strip()
        if text and (not self.worker or not self.worker.is_alive()):
            self.input.clear()
            self.start(text)

    def attach_csv(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "CSV para el comparador", str(HOME / "Documents"), "Archivos CSV (*.csv)")
        if paths:
            if len(paths) > 6 or any('"' in path for path in paths):
                self.status.setText("Selecciona hasta seis CSV con nombres sin comillas.")
                return
            attached = ", ".join(f'"{path}"' for path in paths)
            base = self.input.text().strip() or "Crea un proyecto llamado Comparador de presupuestos, con un script Python que compare mis CSV"
            self.input.setText(base + ". Usa estos CSV: " + attached)
            self.input.setFocus()

    def prepare_typed(self):
        text = self.input.text().strip()
        if not text:
            self.input.setFocus()
            return
        if not self.worker or not self.worker.is_alive():
            self.input.clear()
            self.start(text if plan_request(text) is not None else f"Prepara un encargo: {text}")

    def listen(self):
        from voz_mascota import invoke
        self.conceal()
        invoke()

    def interrupt(self):
        self.interrupted = True
        self.engine.interrupt(unload=True)
        self.status.setText("Interrumpido")

    def finished(self):
        from mirada import pulse
        pulse("voz","done","Listo")
        self.mic.setEnabled(True)
        self.preview_button.setEnabled(True)
        if self.resetting:
            return
        self.engine.terminate(self.engine.server);self.engine.server=None
        self.status.setText("Interrumpido" if self.interrupted else "Listo")
        if self.turn_voice and self.continuous.isChecked() and not self.interrupted and not self.closed:
            QTimer.singleShot(420, lambda: self.listen() if not self.interrupted and not self.resetting else None)

    def closeEvent(self, event):
        self.engine.minimized.clear()
        self.closed = True
        self.interrupt()
        self.engine.terminate(self.engine.server);self.engine.server=None
        for process in tuple(self.engine.processes):self.engine.forget_process(process)
        self.engine.history.clear()
        from voz_mascota import PAUSED,clear_bubble
        PAUSED.unlink(missing_ok=True);clear_bubble()
        subprocess.Popen(['systemctl','--user','stop','nimbo-voz.service'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        event.accept()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--listen", action="store_true")
    args = parser.parse_args()
    if args.listen:
        from voz_mascota import invoke
        invoke();return 0
    try:
        from PyQt6.QtDBus import QDBusConnection,QDBusMessage
        bus=QDBusConnection.sessionBus()
        if bus.interface().isServiceRegistered('org.nimbo.Centro').value():
            msg=QDBusMessage.createMethodCall('org.nimbo.Centro','/Centro','org.nimbo.Centro','Open');msg.setArguments(['chat']);bus.call(msg);return 0
    except Exception:pass
    app = QApplication(sys.argv[:1])
    app.setDesktopFileName("taller-voz")
    target = active_context()
    running = QLocalSocket()
    running.connectToServer(str(VOICE_SOCKET))
    if running.waitForConnected(130):
        running.write(json.dumps({"listen": args.listen, "window": target}).encode() + b"\n")
        running.waitForBytesWritten(400)
        return 0
    QLocalServer.removeServer(str(VOICE_SOCKET))
    window = Companion(target)
    server = QLocalServer()
    server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
    if not server.listen(str(VOICE_SOCKET)):
        raise RuntimeError("No se pudo reservar la ventana de voz de Ágora.")

    def action():
        handle = server.nextPendingConnection()
        if not handle.bytesAvailable():
            handle.waitForReadyRead(80)
        packet = bytes(handle.readAll()).strip()
        try:
            request = json.loads(packet)
        except (ValueError,TypeError):
            request = {}
        window.target = request.get("window", "no-context")
        window.reveal()
        if request.get("wake_text") or request.get("listen"):
            if window.worker and window.worker.is_alive():window.interrupt()
            def resume(tries=0):
                if window.worker and window.worker.is_alive():
                    if tries<40:QTimer.singleShot(100,lambda:resume(tries+1))
                    return
                if request.get('wake_text'):window.start(str(request['wake_text'])[:1200])
                else:window.listen()
            resume()
        handle.disconnectFromServer()

    server.newConnection.connect(action)
    window.reveal()
    if args.listen:
        QTimer.singleShot(220, window.listen)
    code = app.exec()
    window.engine.interrupt(unload=True)
    window.engine.terminate(window.engine.server)
    server.close()
    return code


if __name__ == "__main__":
    raise SystemExit(main())
