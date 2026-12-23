"""Vigía de webs: avisa en el PC cuando cambia un precio, vuelve el stock o cambia una página. Sin motor ni tokens."""
import gzip
import hashlib
import html
import json
import re
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

import nimbo_permisos as files
from nimbo_buzon import link

STATE = Path.home() / '.local/state/nimbo/vigia.json'
AGENT = 'Mozilla/5.0 (X11; Linux x86_64) Nimbo-Vigia'
KINDS = {'precio': 'Cambia el precio', 'stock': 'Vuelve a haber', 'texto': 'Cambia la página'}
OUT = r'agotado|sin stock|no disponible|out of stock|sold out|temporalmente no disponible|avísame|avisame'


def load():
    try:
        return json.loads(STATE.read_text())
    except (OSError, ValueError):
        return []


def save(rows):
    files._atomic(STATE, rows)


def fetch(url):
    request = urllib.request.Request(url, headers={'User-Agent': AGENT, 'Accept-Language': 'es-ES,es;q=0.9', 'Accept': 'text/html', 'Accept-Encoding': 'gzip'})
    with urllib.request.urlopen(request, timeout=20) as r:
        data = r.read(4_000_000)
        if r.headers.get('Content-Encoding') == 'gzip':
            data = gzip.decompress(data)
        return data.decode(r.headers.get_content_charset() or 'utf-8', 'replace')


def _walk(node):
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from _walk(v)
    elif isinstance(node, list):
        for v in node:
            yield from _walk(v)


def value(text):
    text = re.sub(r'[^\d.,]', '', str(text)).strip('.,')
    if not text:
        return None
    if re.search(r'[.,]\d{1,2}$', text):
        cut = max(text.rfind('.'), text.rfind(','))
        return round(float(re.sub(r'[.,]', '', text[:cut]) + '.' + text[cut + 1:]), 2)
    return float(re.sub(r'[.,]', '', text))


def look(page):
    """Título, precio, si hay existencias y huella del texto. Primero los datos que la tienda publica para buscadores."""
    title = re.search(r'<title[^>]*>(.*?)</title>', page, re.S | re.I)
    price = stock = None
    for raw in re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', page, re.S | re.I):
        try:
            nodes = list(_walk(json.loads(raw)))
        except ValueError:
            continue
        for node in nodes:
            if price is None and (node.get('price') or node.get('lowPrice')) not in (None, '', 0):
                price = value(node.get('price') or node.get('lowPrice'))
            if stock is None and isinstance(node.get('availability'), str):
                stock = bool(re.search(r'InStock|LimitedAvailability|PreOrder', node['availability']))
    if price is None:
        m = re.search(r'(?:itemprop=["\']price["\'][^>]*content|property=["\'](?:product|og):price:amount["\'][^>]*content)=["\']([^"\']+)', page, re.I)
        price = value(m[1]) if m else None
    body = re.sub(r'<(script|style|noscript|svg)\b.*?</\1>|<!--.*?-->', ' ', page, flags=re.S | re.I)
    text = ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', body)).split())
    if price is None:
        m = re.search(r'(\d{1,3}(?:[.\s]\d{3})*(?:,\d{2})?|\d+(?:[.,]\d{2})?)\s?€', text)
        price = value(m[1]) if m else None
    if stock is None:
        stock = not re.search(OUT, text, re.I)
    calm = re.sub(r'\d+', '#', text)                    # contadores y horas cambian solos: no cuentan
    return {'titulo': ' '.join(html.unescape(title[1]).split())[:120] if title else '', 'precio': price, 'hay': stock, 'huella': hashlib.sha256(calm.encode()).hexdigest()[:16], 'largo': len(text)}


def euros(v):
    return '—' if v is None else f'{v:,.2f} €'.replace(',', ' ').replace('.', ',')


def judge(row, now):
    """Mensaje de aviso, o ''."""
    old = row.get('visto') or {}
    if not old:
        return ''
    if row['tipo'] == 'precio' and now['precio'] is not None and old.get('precio') not in (None, now['precio']):
        if row.get('tope') and now['precio'] > row['tope']:
            return ''
        return ('Baja' if now['precio'] < old['precio'] else 'Sube') + f" de {euros(old['precio'])} a {euros(now['precio'])}"
    if row['tipo'] == 'stock' and now['hay'] and not old.get('hay'):
        return 'Vuelve a haber'
    if row['tipo'] == 'texto' and now['huella'] != old.get('huella'):
        return 'La página ha cambiado'
    return ''


def add(url, kind='precio', top=None, hours=6, get=fetch):
    url = link(url)
    if kind not in KINDS:
        raise ValueError('No sé vigilar eso')
    try:
        now = look(get(url))
    except (OSError, ValueError) as error:
        raise RuntimeError('Esa web no me deja mirarla' + (f' ({error.code})' if isinstance(error, urllib.error.HTTPError) else '')) from None
    if now['largo'] < 200:
        raise RuntimeError('Esa página se dibuja con JavaScript y desde aquí llega vacía')
    if kind == 'precio' and now['precio'] is None:
        raise RuntimeError('No encuentro el precio en esa página')
    row = {'id': uuid.uuid4().hex[:10], 'url': url, 'tipo': kind, 'tope': float(top) if top else None, 'horas': min(72, max(1, int(hours))), 'at': time.time(), 'titulo': now['titulo'] or url, 'visto': now, 'historia': [[time.time(), now['precio']]], 'aviso': '', 'fallos': 0}
    save(load() + [row])
    return row


def remove(ident):
    save([r for r in load() if r['id'] != ident])


def round_(get=fetch, tell=None, now=None):
    """Mira lo que toca. Una página por vuelta, para no molestar a nadie."""
    now, rows = now or time.time(), load()
    due = next((r for r in sorted(rows, key=lambda r: r['at']) if now - r['at'] >= r['horas'] * 3600 * min(8, 2 ** r['fallos'])), None)
    if not due:
        return ''
    due['at'], text = now, ''
    try:
        seen = look(get(due['url']))
        text = judge(due, seen)
        if due['tipo'] == 'precio' and seen['precio'] is None:
            raise ValueError('sin precio')
        due.update(visto=seen, fallos=0)
        if text or not due['historia'] or due['historia'][-1][1] != seen['precio']:
            due['historia'] = (due['historia'] + [[now, seen['precio']]])[-60:]
        if text:
            due['aviso'] = time.strftime('%d/%m %H:%M · ', time.localtime(now)) + text
    except (OSError, ValueError):
        due['fallos'] += 1
    fresh = {r['id']: r for r in load()}
    if due['id'] in fresh:                                  # por si lo quitaste mientras miraba
        fresh[due['id']] = due
        save(list(fresh.values()))
    if text:
        (tell or notify)(due['titulo'][:70], text)
    return text


def notify(title, text):
    subprocess.run(['notify-send', '-a', 'Nimbo', '-i', 'nimbo', text, title], check=False, timeout=5)
