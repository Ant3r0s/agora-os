"""El micrófono limpio: sin ruido de fondo y sin el eco de tus altavoces, para cualquier programa que te escuche.

Lo hace PipeWire con la misma limpieza que usan las videollamadas (WebRTC), en un proceso aparte (nimbo-microfono.service).
Aparece como un micrófono más y pasa a ser el de siempre. Solo escucha mientras algún programa lo usa. Nada sale del equipo.

    limpio.py sigue     lo llama el servicio
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HOME = Path.home()
KEEP, CONF = HOME / '.config/nimbo/microfono.json', HOME / '.config/nimbo/microfono.conf'
UNIT, NODE, EAR, REF = 'nimbo-microfono.service', 'agora_microfono_limpio', 'agora_microfono_oido', 'agora_microfono_eco'


def out(*args, check=False):
    got = subprocess.run(args, capture_output=True, text=True, timeout=12, check=False)
    if check and got.returncode:
        raise ValueError((got.stderr or got.stdout).strip()[:200] or 'No ha podido ser.')
    return got.stdout.strip()


def ready():
    """Si están las piezas."""
    return all(any(Path(root).glob(p) for root in ('/usr/lib', '/usr/lib64')) for p in ('pipewire-*/libpipewire-module-echo-cancel.so', 'spa-*/aec/libspa-aec-webrtc.so'))


def load():
    try:
        data = json.loads(KEEP.read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save(data):
    KEEP.parent.mkdir(parents=True, exist_ok=True)
    new = KEEP.with_suffix('.nuevo')
    new.write_text(json.dumps(data))
    new.replace(KEEP)


def sources():
    try:
        return [s['name'] for s in json.loads(out('pactl', '-f', 'json', 'list', 'sources') or '[]') if not s['name'].endswith('.monitor')]
    except (ValueError, KeyError):
        return []


def default():
    return out('pactl', 'get-default-source')


def recipe(mic):
    """La receta para PipeWire. mic: el micrófono de verdad; sin él, el que haya."""
    aim = f' target.object = {json.dumps(mic)}' if mic else ''
    return f'''# Lo escribe Ágora (limpio.py). Se vuelve a escribir al cambiar de micrófono.
context.properties = {{ log.level = 0 }}
context.spa-libs = {{ audio.convert.* = audioconvert/libspa-audioconvert  support.* = support/libspa-support }}
context.modules = [
  {{ name = libpipewire-module-rt args = {{ nice.level = -11 }} flags = [ ifexists nofail ] }}
  {{ name = libpipewire-module-protocol-native }}
  {{ name = libpipewire-module-client-node }}
  {{ name = libpipewire-module-adapter }}
  {{ name = libpipewire-module-echo-cancel
    args = {{
      library.name = aec/libspa-aec-webrtc
      monitor.mode = true
      audio.rate = 48000
      audio.channels = 1
      audio.position = [ MONO ]
      aec.args = {{ webrtc.noise_suppression = true webrtc.high_pass_filter = true webrtc.gain_control = true webrtc.extended_filter = true webrtc.voice_detection = false webrtc.transient_suppression = true }}
      capture.props = {{ node.name = "{EAR}" node.description = "Ágora · micrófono limpio" node.passive = true{aim} }}
      source.props = {{ node.name = "{NODE}" node.description = "Micrófono limpio" node.virtual = true }}
      sink.props = {{ node.name = "{REF}" node.description = "Ágora · eco" node.passive = true }}
    }}
  }}
]
'''


def active():
    return subprocess.run(['systemctl', '--user', 'is-active', '--quiet', UNIT], timeout=8, check=False).returncode == 0


def state():
    """{'puede', 'on', 'micro': el de verdad}"""
    data = load()
    on = bool(data.get('on')) and active()
    return {'puede': ready(), 'on': on, 'micro': data.get('micro') if on else default()}


def turn(on, mic=None):
    """Encender, apagar, o cambiar de micrófono sin apagarlo."""
    data, now = load(), default()
    real = mic or (now if now and now != NODE else data.get('micro')) or ''
    if not on:
        save({'on': False, 'micro': real})
        if real in sources():
            out('pactl', 'set-default-source', real)
        out('systemctl', '--user', 'disable', '--now', UNIT)
        return True
    if not ready():
        raise ValueError('A este equipo le falta la pieza que limpia el sonido.')
    CONF.parent.mkdir(parents=True, exist_ok=True)
    CONF.write_text(recipe(real))
    save({'on': True, 'micro': real})
    out('systemctl', '--user', 'enable', UNIT)
    out('systemctl', '--user', 'restart', UNIT, check=True)
    for _ in range(25):
        if NODE in sources():
            out('pactl', 'set-default-source', NODE, check=True)
            return True
        time.sleep(.2)
    turn(False)
    raise ValueError('No ha llegado a arrancar. Te he dejado el micrófono de siempre.')


if __name__ == '__main__' and sys.argv[1:] == ['sigue']:
    if not CONF.exists():
        sys.exit('Aún no se ha encendido.')
    os.execv('/usr/bin/pipewire', ['pipewire', '-c', str(CONF)])
