"""Lo que sabe el navegador sin dibujar nada: qué has escrito, por dónde has pasado, qué guardas y qué rastreadores no pasan."""
import contextlib
import ipaddress
import json
import re
import sqlite3
import threading
import time
from pathlib import Path
from urllib.parse import quote_plus, urlsplit, urlunsplit

HOME = Path.home()
STORE, CONF = HOME / '.local/state/nimbo/navegador', HOME / '.config/nimbo/navegador.json'
SEARCH = {'google': ('Google', 'https://www.google.com/search?q='), 'duck': ('DuckDuckGo', 'https://duckduckgo.com/?q='), 'brave': ('Brave', 'https://search.brave.com/search?q='), 'wiki': ('Wikipedia', 'https://es.wikipedia.org/w/index.php?search=')}
SHORT = {'g': 'google', 'd': 'duck', 'b': 'brave', 'w': 'wiki'}
KEEP_DAYS = 180
_lock = threading.Lock()


def settings():
    base = {'buscador': 'google', 'escudo': True, 'dormir': 20, 'recordar': True, 'volver': True, 'juntar': True, 'por': 'tema', 'estrecha': False}
    with contextlib.suppress(OSError, ValueError, AttributeError):
        base.update({k: v for k, v in json.loads(CONF.read_text()).items() if k in base and isinstance(v, type(base[k]))})
    if base['buscador'] not in SEARCH:
        base['buscador'] = 'google'
    if base['por'] not in ('tema', 'web'):
        base['por'] = 'tema'
    return base


def configure(**changes):
    from nimbo_permisos import _atomic
    now = settings() | changes
    CONF.parent.mkdir(parents=True, exist_ok=True)
    _atomic(CONF, now)
    return now


# ---------- lo que escribes ----------
def host(url):
    try:
        return (urlsplit(str(url)).hostname or '').removeprefix('www.')
    except ValueError:
        return ''


def where(text, engine=None):
    """Una dirección si lo parece; si no, una búsqueda."""
    text = ' '.join(text.split())
    if not text:
        return ''
    head, _, rest = text.partition(' ')
    if rest and head in SHORT:
        return SEARCH[SHORT[head]][1] + quote_plus(rest)
    if re.match(r'(?i)(https?|file|view-source|chrome)://\S+$', text) or re.match(r'(?i)view-source:\S+$', text):
        return text
    if text.startswith('/') and Path(text).exists():
        return Path(text).as_uri()
    if ' ' not in text and not re.match(r'(?i)(javascript|data|vbscript):', text):
        name = re.split(r'[/?#]', text, maxsplit=1)[0]
        bare, _, port = name.rpartition(':') if re.search(r':\d+$', name) else (name, '', '')
        if '@' not in bare:
            local = bare == 'localhost' or bare.endswith(('.localhost', '.local', '.lan'))
            with contextlib.suppress(ValueError):
                local = local or bool(ipaddress.ip_address(bare.strip('[]')))
            if local and (port or '.' in bare or bare == 'localhost' or ':' in bare):
                return 'http://' + text
            if re.fullmatch(r'(?:[\w-]{1,63}\.)+[^\W\d_]{2,24}', bare) and not re.search(r'(?i)\.(py|txt|md|pdf|js|css|json|sh|jpg|png|docx?)$', bare):
                return 'https://' + text
    return SEARCH[engine or settings()['buscador']][1] + quote_plus(text)


def clean(url):
    """Sin usuario ni clave, sin lo que añaden para seguirte."""
    try:
        u = urlsplit(url)
    except ValueError:
        return ''
    if u.scheme not in ('http', 'https'):
        return ''
    try:
        port = f':{u.port}' if u.port else ''
    except ValueError:
        return ''
    name = u.hostname or ''
    query = '&'.join(q for q in u.query.split('&') if q and not re.match(r'(?i)(utm_\w+|fbclid|gclid|dclid|msclkid|mc_eid|igshid|yclid)=', q))
    return urlunsplit((u.scheme, (f'[{name}]' if ':' in name else name) + port, u.path or '/', query, ''))


def private(url):
    """Direcciones que llevan dentro una llave de un solo uso: esas no se apuntan."""
    return bool(re.search(r'(?i)[?&](code|token|access_token|id_token|refresh_token|password|passwd|sid|session|otp|key|sig|signature|SAMLResponse|state)=', url))


# ---------- de qué va ----------
TOPICS = {'Código': 'github.com gitlab.com codeberg.org stackoverflow.com stackexchange.com npmjs.com pypi.org python.org mozilla.org archlinux.org cachyos.org huggingface.co qt.io kernel.org docker.com localhost 127.0.0.1',
          'Vídeo': 'youtube.com youtu.be twitch.tv netflix.com vimeo.com primevideo.com disneyplus.com rtve.es atresplayer.com max.com hbomax.com filmin.es', 'Música': 'spotify.com soundcloud.com bandcamp.com tidal.com deezer.com',
          'Redes': 'x.com twitter.com instagram.com facebook.com reddit.com linkedin.com tiktok.com threads.net bsky.app mastodon.social pinterest.com web.whatsapp.com telegram.org discord.com', 'Correo': 'mail.google.com outlook.com outlook.live.com proton.me mail.yahoo.com',
          'Compras': 'amazon.es amazon.com aliexpress.com ebay.es ebay.com pccomponentes.com elcorteingles.es mediamarkt.es wallapop.com milanuncios.com idealo.es zalando.es ikea.com decathlon.es leroymerlin.es carrefour.es coolmod.com backmarket.es vinted.es',
          'Viajes': 'booking.com airbnb.es airbnb.com skyscanner.es renfe.com ryanair.com iberia.com vueling.com tripadvisor.es kayak.es trivago.es easyjet.com blablacar.es', 'Noticias': 'elpais.com elmundo.es abc.es lavanguardia.com eldiario.es 20minutos.es elconfidencial.com marca.com as.com bbc.com theguardian.com nytimes.com xataka.com genbeta.com',
          'Trabajo': 'docs.google.com drive.google.com calendar.google.com meet.google.com notion.so notion.com figma.com slack.com trello.com asana.com atlassian.net office.com sharepoint.com zoom.us canva.com', 'IA': 'claude.ai chatgpt.com openai.com gemini.google.com perplexity.ai mistral.ai anthropic.com'}
_TOPIC = {h: name for name, rows in TOPICS.items() for h in rows.split()}


def topic(url):
    """El tema de una web, o su nombre si no lo conozco. Los buscadores no son de ningún tema."""
    name = host(url)
    for k in range(name.count('.') + 1):
        found = _TOPIC.get('.'.join(name.split('.')[k:]))
        if found:
            return found
    return '' if any(name == host(s[1]) for s in SEARCH.values()) else _top(name) if '.' in name else name


# ---------- memoria ----------
def connect():
    STORE.mkdir(parents=True, exist_ok=True, mode=0o700)
    db = sqlite3.connect(STORE / 'nav.db', timeout=4)
    db.executescript('CREATE TABLE IF NOT EXISTS visitas(url TEXT PRIMARY KEY,titulo TEXT,host TEXT,at REAL,veces INTEGER);CREATE TABLE IF NOT EXISTS guardadas(url TEXT PRIMARY KEY,titulo TEXT,at REAL,orden REAL);'
                     'CREATE TABLE IF NOT EXISTS sitios(host TEXT PRIMARY KEY,zoom REAL,escudo INTEGER);CREATE INDEX IF NOT EXISTS cuando ON visitas(at);')
    (STORE / 'nav.db').chmod(0o600)
    return db


@contextlib.contextmanager
def base():
    with _lock, contextlib.closing(connect()) as db, db:
        yield db


def visit(url, title=''):
    if private(url) or not settings()['recordar']:
        return
    url = clean(url)
    if url:
        with base() as db:
            db.execute('INSERT INTO visitas VALUES(?,?,?,?,1) ON CONFLICT(url) DO UPDATE SET titulo=CASE WHEN excluded.titulo="" THEN titulo ELSE excluded.titulo END,at=excluded.at,veces=veces+1', (url, title[:300], host(url), time.time()))


def titled(url, title):
    url = clean(url)
    if url and title:
        with base() as db:
            db.execute('UPDATE visitas SET titulo=? WHERE url=?', (title[:300], url))


def _loose(text):
    import unicodedata
    return ''.join(c for c in unicodedata.normalize('NFKD', text.casefold()) if not unicodedata.combining(c))


def suggest(text, most=7):
    """[(url, título, guardada)] de lo que ya conoces."""
    words = _loose(text).split()
    if not words:
        return []
    with base() as db:
        db.create_function('casa', 1, lambda s: all(w in s for w in words) if (s := _loose(s or '')) else False, deterministic=True)
        rows = db.execute('SELECT url,titulo,1,1e12,0 FROM guardadas WHERE casa(titulo||" "||url) UNION ALL SELECT url,titulo,0,veces,at FROM visitas WHERE casa(titulo||" "||url) AND url NOT IN (SELECT url FROM guardadas) ORDER BY 4 DESC,5 DESC LIMIT 60').fetchall()
    first = lambda r: (not host(r[0]).startswith(words[0]), -r[3], len(r[0]))
    return [(u, t or host(u), bool(g)) for u, t, g, _n, _at in sorted(rows, key=first)[:most]]


def often(most=8):
    with base() as db:
        rows = db.execute('SELECT host,SUM(veces) n,MAX(at) FROM visitas WHERE at>? AND host NOT IN ("google.com","duckduckgo.com") GROUP BY host ORDER BY n DESC LIMIT ?', (time.time() - 40 * 86400, most)).fetchall()
        return [(db.execute('SELECT url FROM visitas WHERE host=? ORDER BY LENGTH(url) LIMIT 1', (h,)).fetchone()[0], h) for h, _n, _at in rows]


def past(text='', most=300):
    words = _loose(text).split()
    with base() as db:
        rows = db.execute('SELECT url,titulo,at FROM visitas ORDER BY at DESC LIMIT 4000').fetchall()
    return [r for r in rows if all(w in _loose(r[0] + ' ' + (r[1] or '')) for w in words)][:most]


def forget(url=None, since=None):
    with base() as db:
        if url:
            db.execute('DELETE FROM visitas WHERE url=?', (url,))
        elif since is not None:
            db.execute('DELETE FROM visitas WHERE at>=?', (since,))


def tidy():
    with base() as db:
        db.execute('DELETE FROM visitas WHERE at<?', (time.time() - KEEP_DAYS * 86400,))


def marks():
    with base() as db:
        return db.execute('SELECT url,titulo FROM guardadas ORDER BY orden').fetchall()


def marked(url):
    with base() as db:
        return bool(db.execute('SELECT 1 FROM guardadas WHERE url=?', (clean(url),)).fetchone())


def mark(url, title='', on=True):
    url = clean(url)
    if not url:
        return False
    with base() as db:
        if on:
            db.execute('INSERT INTO guardadas VALUES(?,?,?,?) ON CONFLICT(url) DO UPDATE SET titulo=excluded.titulo', (url, title[:200] or host(url), time.time(), time.time()))
        else:
            db.execute('DELETE FROM guardadas WHERE url=?', (url,))
    return on


def site(name):
    with base() as db:
        row = db.execute('SELECT zoom,escudo FROM sitios WHERE host=?', (name,)).fetchone()
    return (row[0] or 1.0, row[1] != 0) if row else (1.0, True)


def set_site(name, zoom=None, shield=None):
    old = site(name)
    if name:
        with base() as db:
            db.execute('INSERT OR REPLACE INTO sitios VALUES(?,?,?)', (name, old[0] if zoom is None else zoom, int(old[1] if shield is None else shield)))


# ---------- lo que ya tenías en Chrome ----------
def chrome_marks(root=None):
    """Los del PC y los de tu cuenta, que Chrome guarda en otro archivo."""
    found = {}

    def walk(node):
        if node.get('type') == 'url' and clean(node.get('url', '')):
            found.setdefault(clean(node['url']), node.get('name', ''))
        for child in node.get('children') or []:
            walk(child)
    for path in sorted(Path(root or HOME / '.config/google-chrome').glob('*/*Bookmarks')):
        with contextlib.suppress(OSError, ValueError, AttributeError):
            for node in json.loads(path.read_text())['roots'].values():
                if isinstance(node, dict):
                    walk(node)
    return list(found.items())


def chrome_past(root=None):
    """El historial de todos los perfiles: [(url, título, veces, cuándo)]. Se lee de una copia que se borra: Chrome tiene el suyo cogido."""
    import shutil
    import tempfile
    found = {}
    for path in sorted(Path(root or HOME / '.config/google-chrome').glob('*/History')):
        with tempfile.TemporaryDirectory(prefix='nimbo-') as box, contextlib.suppress(OSError, sqlite3.Error):
            copy = Path(box) / 'h'
            shutil.copyfile(path, copy)
            with contextlib.closing(sqlite3.connect(copy)) as db:
                rows = db.execute('SELECT url,title,visit_count,last_visit_time FROM urls WHERE hidden=0').fetchall()
            for url, title, times, at in rows:
                at, short = (at or 0) / 1e6 - 11644473600, clean(url or '')         # Chrome cuenta desde 1601
                if not short or private(url) or at <= 0:
                    continue
                old = found.get(short, ('', 0, 0))
                found[short] = (title or old[0] if at >= old[2] else old[0] or title or '', old[1] + max(1, times or 1), max(at, old[2]))
    return [(u, *v) for u, v in found.items()]


def bring_past(rows):
    """Sin duplicar: traerlo dos veces deja lo mismo. Devuelve cuántas webs son nuevas."""
    since = time.time() - KEEP_DAYS * 86400
    rows = [(u, (t or '')[:300], host(u), at, n) for u, t, n, at in rows if at >= since]
    with base() as db:
        had = db.execute('SELECT COUNT(*) FROM visitas').fetchone()[0]
        db.executemany('INSERT INTO visitas VALUES(?,?,?,?,?) ON CONFLICT(url) DO UPDATE SET titulo=CASE WHEN titulo="" THEN excluded.titulo ELSE titulo END,at=MAX(at,excluded.at),veces=MAX(veces,excluded.veces)', rows)
        return db.execute('SELECT COUNT(*) FROM visitas').fetchone()[0] - had


def bring_marks(rows):
    have, now = {u for u, _ in marks()}, time.time()
    new = [(u, (t or host(u))[:200], now, now + k * 1e-3) for k, (u, t) in enumerate(rows) if u not in have]
    with base() as db:
        db.executemany('INSERT OR IGNORE INTO guardadas VALUES(?,?,?,?)', new)
    return len(new)


# ---------- escudo ----------
# Publicidad y rastreo conocidos. Solo cuando los llama otra web: si vas tú a su página, se abre.
TRACKERS = frozenset('''doubleclick.net googlesyndication.com googleadservices.com google-analytics.com googletagservices.com adservice.google.com adnxs.com adsrvr.org adform.net adroll.com ads-twitter.com
amazon-adsystem.com criteo.com criteo.net taboola.com outbrain.com scorecardresearch.com quantserve.com quantcount.com moatads.com rubiconproject.com pubmatic.com openx.net casalemedia.com indexww.com smartadserver.com
hotjar.com mouseflow.com fullstory.com crazyegg.com clarity.ms bat.bing.com mixpanel.com amplitude.com segment.io segment.com branch.io appsflyer.com adjust.com chartbeat.com chartbeat.net parsely.com newrelic.com nr-data.net
demdex.net omtrdc.net everesttech.net bluekai.com krxd.net exelator.com eyeota.net rlcdn.com agkn.com tapad.com bidswitch.net 3lift.com sharethrough.com gumgum.com yieldmo.com teads.tv sonobi.com contextweb.com lijit.com
sovrn.com media.net zedo.com advertising.com adcolony.com applovin.com mookie1.com serving-sys.com flashtalking.com innovid.com spotxchange.com spotx.tv tremorhub.com connatix.com seedtag.com ogury.io id5-sync.com
liadm.com crwdcntrl.net bounceexchange.com onetag-sys.com smaato.net inmobi.com zemanta.com revcontent.com mgid.com popads.net popcash.net propellerads.com exoclick.com juicyads.com matomo.cloud statcounter.com histats.com
connect.facebook.net analytics.tiktok.com analytics.twitter.com ct.pinterest.com px.ads.linkedin.com snap.licdn.com sc-static.net tr.snapchat.com mc.yandex.ru'''.split())


def _top(name):
    parts = name.split('.')
    return '.'.join(parts[-3:] if len(parts) > 2 and len(parts[-2]) <= 3 and len(parts[-1]) == 2 else parts[-2:])


def blocked(name, first):
    if not name or not first or _top(name) == _top(first):
        return False
    parts = name.split('.')
    return any('.'.join(parts[k:]) in TRACKERS for k in range(len(parts) - 1))


# ---------- leer sin ruido ----------
READ = r'''(() => {const bad=/nav|menu|footer|sidebar|coment|comment|promo|share|cookie|banner|related|subscribe|newsletter/i;
const root=document.querySelector('article')||[...document.querySelectorAll('main,section,div')].map(e=>[e,[...e.children].filter(c=>c.tagName==='P').reduce((n,c)=>n+c.innerText.length,0)]).sort((a,b)=>b[1]-a[1])[0]?.[0]||document.body;
const out=[];for(const e of root.querySelectorAll('h1,h2,h3,p,li,blockquote,pre')){let q=e,skip=false;while(q&&q!==root){if(bad.test((q.className&&q.className.baseVal===undefined?q.className:'')+' '+q.id)||['NAV','ASIDE','FOOTER'].includes(q.tagName)){skip=true;break}q=q.parentElement}
if(skip||e.parentElement.closest('p,li,blockquote,pre')&&root.contains(e.parentElement.closest('p,li,blockquote,pre')))continue;const t=(e.innerText||'').trim();if(t.length>1&&!(e.tagName==='LI'&&t.length<25))out.push([e.tagName.toLowerCase(),t.slice(0,6000)]);if(out.length>900)break}
return {title:document.querySelector('h1')?.innerText||document.title,rows:out}})()'''


_LABEL = r'''const name=e=>((e.labels&&e.labels[0]&&e.labels[0].innerText)||e.getAttribute('aria-label')||e.placeholder||e.name||'').trim().replace(/\s+/g,' ').slice(0,80);
const seen=e=>{const b=e.getBoundingClientRect();return b.width>3&&b.height>3&&getComputedStyle(e).visibility!=='hidden'};
const closed=e=>['password','hidden','file','submit','button','image','reset'].includes(e.type)||/^cc-|password|one-time/i.test(e.autocomplete||'')||/card.?num|tarjeta|cvv|cvc|iban|contrase|passw|\bpin\b/i.test(name(e)+' '+(e.name||'')+' '+(e.id||''));
const boxes=[...document.querySelectorAll('input,textarea,select')].filter(e=>seen(e)&&!closed(e));'''
# Lo que se ve de la página, sin lo que hayas escrito en ella.
SEE = r'''(() => {''' + _LABEL + r'''
const root=document.querySelector('article')||document.querySelector('main')||document.body;let t=(root&&root.innerText||'').trim();if(t.length<400&&document.body)t=document.body.innerText.trim();
const act=document.activeElement,mine=act&&(act.tagName==='TEXTAREA'||act.tagName==='INPUT')&&!closed(act)?act.value.slice(act.selectionStart||0,act.selectionEnd||0):'';
return {texto:t.slice(0,60000),sel:String(getSelection())||mine,campos:boxes.map(name).filter(Boolean)}})()'''
FILL = r'''(() => {''' + _LABEL + r'''
const flat=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[^a-z0-9]+/g,' ').trim();
return ROWS.map(([label,value])=>{const q=flat(label);if(!q)return false;const e=boxes.find(b=>flat(name(b))===q)||boxes.find(b=>flat(name(b)).includes(q));if(!e)return false;
if(e.type==='checkbox'||e.type==='radio'){const on=/^(si|sí|true|1|on)$/i.test(value);if(e.checked!==on)e.click();return true}
if(e.tagName==='SELECT'){const o=[...e.options].find(o=>flat(o.text)===flat(value)||o.value===value);if(!o)return false;e.value=o.value}
else Object.getOwnPropertyDescriptor(e.tagName==='TEXTAREA'?HTMLTextAreaElement.prototype:HTMLInputElement.prototype,'value').set.call(e,value);
e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}));return true})})()'''
PRESS = r'''(() => {const q=WHAT.trim().toLowerCase(),say=e=>(e.innerText||e.value||e.getAttribute('aria-label')||'').trim().replace(/\s+/g,' ');if(!q)return '';
const all=[...document.querySelectorAll('a[href],button,[role=button],input[type=submit],input[type=button],summary,[role=tab],[role=menuitem]')].filter(e=>{const b=e.getBoundingClientRect();return b.width>3&&b.height>3});
const e=all.find(e=>say(e).toLowerCase()===q)||all.find(e=>say(e).toLowerCase().includes(q));if(!e)return '';e.scrollIntoView({block:'center'});const t=say(e).slice(0,100);setTimeout(()=>e.click(),60);return t||'eso'})()'''


def readable(data):
    """HTML propio con solo texto: nada de la página llega como código."""
    import html
    if not isinstance(data, dict):
        return ''
    rows = [(str(k), str(t)) for k, t in (r for r in data.get('rows') or [] if isinstance(r, (list, tuple)) and len(r) == 2)]
    if sum(len(t) for _k, t in rows) < 350:
        return ''
    title = str(data.get('title') or '').strip()
    body = [f'<h1>{html.escape(title)}</h1>'] if title else []
    for kind, text in rows:
        kind = kind if kind in ('h2', 'h3', 'p', 'blockquote', 'pre') else 'h2' if kind == 'h1' else 'p'
        if text.strip() != title:
            body.append(f'<{kind}>' + html.escape(text).replace('\n', '<br>') + f'</{kind}>')
    return ''.join(body)


# ---------- lo que había abierto ----------
def session(rows=None):
    path = STORE / 'abierto.json'
    if rows is None:
        try:
            return [w for w in json.loads(path.read_text()) if isinstance(w, dict) and isinstance(w.get('tabs'), list)]
        except (OSError, ValueError):
            return []
    from nimbo_permisos import _atomic
    STORE.mkdir(parents=True, exist_ok=True, mode=0o700)
    _atomic(path, rows)
    return rows
