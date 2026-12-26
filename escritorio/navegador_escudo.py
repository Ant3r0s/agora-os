"""El bloqueador: entiende las listas de uBlock y AdBlock (EasyList y compañía), silencia los anuncios de YouTube y mete extensiones de Chrome.

Las listas no se bajan solas la primera vez: lo pide quien usa el navegador.
"""
import contextlib
import functools
import re
import threading
import time
import urllib.request
from pathlib import Path

HOME = Path.home()
LISTS = HOME / '.local/share/nimbo-navegador/listas'
SOURCES = {'easylist': ('Anuncios', 'https://easylist.to/easylist/easylist.txt'), 'easyprivacy': ('Rastreadores', 'https://easylist.to/easylist/easyprivacy.txt'), 'spanish': ('Anuncios en español', 'https://easylist-downloads.adblockplus.org/easylistspanish.txt')}
KINDS = {'script': 'script', 'image': 'image', 'stylesheet': 'stylesheet', 'xmlhttprequest': 'xhr', 'subdocument': 'frame', 'font': 'font', 'media': 'media', 'ping': 'ping', 'websocket': 'websocket', 'object': 'object', 'other': 'other'}
FREE = {'youtube.com', 'youtube-nocookie.com'}          # aquí no se corta la red: el reproductor falla. Los anuncios se saltan.
TOKEN = re.compile(r'[a-z0-9%]{3,}')
COMMON = {'http', 'https', 'www', 'com', 'net', 'org', 'html', 'php', 'js', 'images', 'image', 'static', 'assets', 'script', 'scripts'}


@functools.lru_cache(4096)
def pattern(text):
    """De la escritura de las listas a una expresión regular."""
    if len(text) > 2 and text[0] == text[-1] == '/':
        with contextlib.suppress(re.error):
            return re.compile(text[1:-1], re.I)
        return re.compile(r'(?!)')
    head, tail = '', ''
    if text.startswith('||'):
        head, text = r'^[a-z-]+://(?:[^/?#]*\.)?', text[2:]
    elif text.startswith('|'):
        head, text = '^', text[1:]
    if text.endswith('|'):
        tail, text = '$', text[:-1]
    body = re.escape(text).replace(r'\*', '.*').replace(r'\^', r'(?:[^\w.%-]|$)')
    return re.compile(head + body + tail, re.I)


def up(name):
    """a.b.c, b.c, c"""
    while name:
        yield name
        name = name.partition('.')[2]


class Reglas:
    def __init__(self):
        self.hosts, self.free, self.words, self.words_free = {}, {}, {}, {}
        self.hide, self.hide_not, self.simple, self.count = {}, {}, {}, 0

    def add(self, line):
        line = line.strip()
        if not line or line[0] in '![' or '#?#' in line or '#$#' in line or '#%#' in line or '##+js' in line or '##^' in line:
            return
        m = re.match(r'^([^#\s]*)#(@?)#(.+)$', line)
        if m:
            return self.cosmetic(m[1], bool(m[2]), m[3])
        ok = line.startswith('@@')
        line = line[2:] if ok else line
        third, kinds, nots, yes, no = None, set(), set(), (), ()
        if '$' in line and not (line[0] == '/' and line.endswith('/')):
            line, _, options = line.rpartition('$')
            for o in options.lower().split(','):
                off, o = o.startswith('~'), o.lstrip('~')
                if o in ('third-party', '3p'):
                    third = not off
                elif o in ('first-party', '1p'):
                    third = off
                elif o in KINDS:
                    (nots if off else kinds).add(KINDS[o])
                elif o.startswith('domain='):
                    names = o[7:].split('|')
                    yes, no = tuple(n for n in names if n[:1] != '~'), tuple(n[1:] for n in names if n[:1] == '~')
                elif o not in ('important', 'match-case', 'all'):
                    return                               # lo que no entiendo no corta nada
        if not line or line in ('*', '||', '|'):
            return
        rule = (line, third, frozenset(kinds), frozenset(nots), yes, no)
        self.count += 1
        plain = re.fullmatch(r'\|\|([a-z0-9.-]+)\^?', line, re.I)
        if plain:
            (self.free if ok else self.hosts).setdefault(plain[1].lower(), []).append((None, *rule[1:]) if line.endswith('^') else rule)
            return
        box = self.words_free if ok else self.words
        found = [] if line[0] == '/' and line[-1] == '/' else [t for t in TOKEN.findall(re.sub(r'[a-z0-9%]*\*[a-z0-9%]*', ' ', line.lower()) if line[0] == '|' else re.sub(r'^[a-z0-9%]+|[a-z0-9%]+$|[a-z0-9%]*\*[a-z0-9%]*', ' ', line.lower())) if t not in COMMON]
        # una palabra pegada al final sin separador puede seguir en la dirección: no sirve de índice
        if found and line[0] == '|' and re.search(re.escape(found[-1]) + '$', line.lower()):
            found = found[:-1]
        best = min(found, key=lambda t: (len(box.get(t, ())), -len(t))) if found else ''
        box.setdefault(best, []).append(rule)

    def cosmetic(self, names, ok, css):
        if any(x in css for x in (':-abp', ':has-text', ':upward', ':matches', ':xpath', ':remove', ':style', '{', '}')):
            return
        self.count += 1
        rows = [n for n in names.lower().split(',') if n]
        if not rows:
            m = re.match(r'[.#][\w-]+', css)
            if ok:
                self.hide_not.setdefault('', set()).add(css)
            elif m:
                self.simple.setdefault(m[0], []).append(css)
            return
        for n in rows:
            if ok or n[0] == '~':
                self.hide_not.setdefault(n.lstrip('~'), set()).add(css)
            else:
                self.hide.setdefault(n, []).append(css)

    @staticmethod
    def fits(rule, url, first, third, kind):
        text, only, kinds, nots, yes, no = rule
        if only is not None and only != third or kinds and kind not in kinds or kind in nots:
            return False
        if yes or no:
            mine = set(up(first))
            if yes and not mine.intersection(yes) or mine.intersection(no):
                return False
        return text is None or bool(pattern(text).search(url))

    def _any(self, hosts, words, url, host, first, third, kind, tokens):
        for h in up(host):
            for rule in hosts.get(h, ()):
                if self.fits(rule, url, first, third, kind):
                    return True
        for t in tokens:
            for rule in words.get(t, ()):
                if self.fits(rule, url, first, third, kind):
                    return True
        return False

    def blocks(self, url, host, first, third, kind):
        url = url[:2000]
        tokens = {*TOKEN.findall(url.lower()), ''}
        return self._any(self.hosts, self.words, url, host, first, third, kind, tokens) and not self._any(self.free, self.words_free, url, host, first, third, kind, tokens)

    def css(self, host):
        """Lo que se esconde en esa web en concreto."""
        off = set().union(*(self.hide_not.get(h, set()) for h in up(host)), self.hide_not.get('', set()))
        return [c for h in up(host) for c in self.hide.get(h, ()) if c not in off][:1500]

    def css_for(self, host, names):
        """De los miles de selectores generales, solo los que esta página tiene."""
        off = set().union(*(self.hide_not.get(h, set()) for h in up(host)), self.hide_not.get('', set()))
        return [c for n in names if isinstance(n, str) for c in self.simple.get(n, ()) if c not in off][:1500]


rules = Reglas()


def files():
    return [p for k in SOURCES if (p := LISTS / f'{k}.txt').is_file()]


def load(done=None):
    """En otro hilo: son decenas de miles de reglas."""
    def work():
        global rules
        new = Reglas()
        for path in files():
            with contextlib.suppress(OSError):
                for line in path.read_text(errors='replace').split('\n'):
                    with contextlib.suppress(re.error, ValueError, IndexError):
                        new.add(line)
                time.sleep(0)
        rules = new
        pattern.cache_clear()
        if done:
            done(new.count)
    thread = threading.Thread(target=work, daemon=True, name='listas')
    thread.start()
    return thread


def old():
    """Días que tienen las listas, o None si no hay."""
    here = files()
    return (time.time() - min(p.stat().st_mtime for p in here)) / 86400 if here else None


def fetch(opener=urllib.request.urlopen):
    """Baja las listas. Solo texto, con tope, y la vieja se queda si algo falla. Devuelve cuántas."""
    LISTS.mkdir(parents=True, exist_ok=True)
    got = 0
    for key, (_name, url) in SOURCES.items():
        with contextlib.suppress(OSError, ValueError):
            with opener(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=25) as r:
                raw = r.read(12_000_001)
            text = raw.decode('utf-8', 'replace')
            if len(raw) > 12_000_000 or not re.match(r'\ufeff?\s*\[Adblock', text, re.I) or text.count('\n') < 50:
                continue
            half = LISTS / f'{key}.parte'
            half.write_text(text)
            half.replace(LISTS / f'{key}.txt')
            got += 1
    return got


# ---------- lo que se hace dentro de la página ----------
NAMES = r'''(() => {const s=new Set();for(const e of document.querySelectorAll('[class],[id]')){if(e.id)s.add('#'+e.id);if(e.classList)for(const c of e.classList)s.add('.'+c);if(s.size>6000)break}return [...s]})()'''


def style(selectors, key):
    import json
    text = '\n'.join(c + '{display:none!important}' for c in selectors)
    return f'(() => {{const i={json.dumps("agora-" + key)};let s=document.getElementById(i);if(!s){{s=document.createElement("style");s.id=i;document.documentElement.appendChild(s)}}s.textContent={json.dumps(text)}}})()'


# En YouTube no se corta, ni se adelanta, ni se acelera un anuncio: su reproductor se queda atascado y sin vídeo (comprobado).
# Se le quita el sonido (su «Saltar» solo atiende a un clic de verdad) y se esconden los anuncios de la página. Y si el reproductor falla, lo dice.
TUBE = r'''(() => {if(window.agoraTube)return;const st=window.agoraTube={on:SALTAR,mine:null,told:''};
if(st.on){const s=document.createElement('style');s.textContent='ytd-ad-slot-renderer,ytd-in-feed-ad-layout-renderer,#masthead-ad,ytd-promoted-sparkles-web-renderer,ytd-display-ad-renderer{display:none!important}';document.documentElement.appendChild(s)}
setInterval(()=>{const p=document.querySelector('.html5-video-player'),v=p&&p.querySelector('video');if(!p||!v)return;
const ad=p.classList.contains('ad-showing')||p.classList.contains('ad-interrupting');
if(st.on&&ad){if(!st.mine)st.mine=[v.muted];v.muted=true}
else if(st.mine){v.muted=st.mine[0];st.mine=null}
const e=p.querySelector('.ytp-error');if(e&&e.offsetHeight>0&&st.told!==location.href){st.told=location.href;console.warn('agora-video-falla '+JSON.stringify({dice:e.innerText.slice(0,200),error:v.error&&(v.error.code+' '+v.error.message).slice(0,200),estado:[v.readyState,v.networkState],anuncio:ad}))}
if(v.currentTime>4&&st.told!==location.href&&st.fine!==location.href){st.fine=location.href;console.warn('agora-video-va')}},350)})()'''


# Por qué dice YouTube que no: se lee en su propio reproductor, sin direcciones ni nada tuyo.
WHY = r'''(() => {try{const p=document.querySelector('#movie_player'),r=p&&p.getPlayerResponse&&p.getPlayerResponse(),s=r&&r.playabilityStatus||{};
return JSON.stringify({motivo:s.status||null,razon:String(s.reason||'').slice(0,160),video:!!(r&&r.streamingData),visto:Math.round(p&&p.getCurrentTime&&p.getCurrentTime()||0),dentro:!!(window.ytcfg&&ytcfg.get('LOGGED_IN')),version:window.ytcfg&&ytcfg.get('INNERTUBE_CONTEXT_CLIENT_VERSION')})}catch(e){return JSON.stringify({motivo:'no se deja leer'})}})()'''


# ---------- extensiones ----------
EXT = HOME / '.local/share/nimbo-navegador/extensiones'
ASKS = {'<all_urls>': 'leer y cambiar todas las webs', 'tabs': 'ver tus pestañas', 'history': 'ver tu historial', 'cookies': 'leer tus sesiones', 'webRequest': 'ver lo que piden las páginas', 'nativeMessaging': 'hablar con programas del PC', 'clipboardRead': 'leer lo que copias', 'downloads': 'manejar descargas', 'scripting': 'meter código en las webs', 'debugger': 'controlar las páginas'}


def unpack(path):
    """De un .crx, .zip o carpeta a nuestra carpeta. Devuelve (carpeta, ficha). Nada sale de ahí."""
    import io
    import json
    import shutil
    import uuid
    import zipfile
    path, box = Path(path), EXT / uuid.uuid4().hex[:10]
    EXT.mkdir(parents=True, exist_ok=True)
    try:
        if path.is_dir():
            shutil.copytree(path, box, symlinks=False, ignore_dangling_symlinks=True)
        else:
            if path.stat().st_size > 80 << 20:
                raise ValueError('Pesa demasiado para ser una extensión.')
            raw = path.read_bytes()
            start = raw.find(b'PK\x03\x04') if raw[:4] == b'Cr24' else 0
            with zipfile.ZipFile(io.BytesIO(raw[max(0, start):])) as z:
                if sum(i.file_size for i in z.infolist()) > 300 << 20 or len(z.infolist()) > 20000:
                    raise ValueError('Dentro hay demasiado para ser una extensión.')
                z.extractall(box)                        # zipfile no deja salir de la carpeta
        if not (box / 'manifest.json').is_file():
            inside = [p.parent for p in box.glob('*/manifest.json')]
            if len(inside) != 1:
                raise ValueError('Eso no es una extensión: le falta su ficha.')
            box = inside[0]
        card = json.loads((box / 'manifest.json').read_text('utf-8-sig'))
        if card.get('manifest_version') != 3:
            raise ValueError('Es de las antiguas (Manifest V2). El motor solo admite las nuevas.')
        return box, card
    except (OSError, ValueError, zipfile.BadZipFile, UnicodeDecodeError) as error:
        shutil.rmtree(EXT / box.relative_to(EXT).parts[0], ignore_errors=True)
        raise ValueError(str(error) if type(error) is ValueError else 'No se puede leer esa extensión.') from None


def wants(card):
    """Lo que podrá hacer, con palabras."""
    rows = [str(x) for x in (card.get('permissions') or []) + (card.get('host_permissions') or []) + [m for c in card.get('content_scripts') or [] for m in c.get('matches') or []]]
    out = [ASKS[r] for r in dict.fromkeys(rows) if r in ASKS]
    wide = any(re.match(r'(\*|https?)://\*/', r) for r in rows)
    if wide and ASKS['<all_urls>'] not in out:
        out.insert(0, ASKS['<all_urls>'])
    sites = list(dict.fromkeys(re.sub(r'^.*?://(\*\.)?|/.*$', '', r) for r in rows if '://' in r and not re.match(r'(\*|https?)://\*/', r)))
    return out + ([f'leer y cambiar {", ".join(sites[:4])}' + (' y otras' if len(sites) > 4 else '')] if sites else [])


def drop(folder):
    import shutil
    folder = Path(folder).resolve()
    if EXT.resolve() in folder.parents:
        shutil.rmtree(EXT / folder.relative_to(EXT.resolve()).parts[0], ignore_errors=True)
