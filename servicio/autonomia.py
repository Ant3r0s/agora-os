"""Acciones acotadas con validación de resultados."""
import json,re,os,subprocess,threading,select,time
from pathlib import Path
from city_core import fold
_lock=threading.Lock()
_driver=None
P=Path.home()/'.local/share/nimbo/youtube.cjs'
def video(text):
    text=text.strip(' .!?¡¿')
    q=fold(text)
    site=r'(?:youtube|you tube|yt)'
    prefix=r'(?:(?:abre|abrir|inicia|lanza) (?:el )?(?:google )?(?:chrome|chorme|crome)(?:\s*[,.;]\s*| +)(?:y )?)?'
    play=r'(?:(?:y |luego |despues |y luego |y despues )?(?:reproduce|pon(?:me)?|dale al|abre|toca) (?:el )?(?:primer(?:o)?(?: video| resultado)?|video numero (?:uno|1)))'
    for pat in [rf'(?:busca(?:me)?|buscar) (.+?) en {site}[,.; ]+{play}',
                rf'(?:busca(?:me)?|buscar) en {site} (.+?)[,.; ]+{play}',
                rf'(?:abre|entra en) {site}[,.; ]+(?:y )?busca (.+?)[,.; ]+{play}',
                rf'(?:pon(?:me)?|reproduce) (?:el primer video de )?(.+?) en {site}',
                rf'(?:pon(?:me)?|reproduce) en {site} (.+)']:
        match=re.fullmatch(prefix+pat,q)
        if match:
            term=text[slice(*match.span(1))].strip(' "«»,')
            if not term or len(term)>180:raise ValueError('Indica un tema breve para YouTube.')
            return term
    return None

def reproducir(term,report):
    global _driver
    with _lock:
        if _driver is None or _driver.poll() is not None:
            _driver=subprocess.Popen(['/usr/bin/node',str(P)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,bufsize=0)
        _driver.stdin.write((json.dumps(term)+'\n').encode())
        end=time.monotonic()+145
        while time.monotonic()<end:
            if not select.select([_driver.stdout],[],[],1)[0]:continue
            line=_driver.stdout.readline()
            if not line:raise RuntimeError('Chrome se cerró antes de verificar el vídeo.')
            msg=json.loads(line)
            if msg['type']=='ok':return msg['text']
            if msg['type']=='error':raise RuntimeError(msg['text'])
            report(msg['text'])
        _driver.terminate();_driver=None
        raise RuntimeError('No pude verificar la reproducción en el tiempo disponible.')
