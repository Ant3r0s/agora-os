"""Vigilar una web: avisa si baja un precio o cambia el trozo que elegiste.

    navegador_vigila.py avisa <título> <texto> <dirección>
"""
import contextlib
import difflib
import json
import re
import subprocess
import sys
import time
import uuid
from pathlib import Path

CONF = Path.home() / '.config/nimbo/vigila.json'
MOST, HOUR = 20, 3600
EVERY = {1: 'Cada hora', 6: 'Cada 6 horas', 24: 'Cada día'}

PRICE = r'''(() => {const out=(p,c)=>p?{price:String(p),cur:String(c||'')}:null;
const dig=o=>{if(!o||typeof o!=='object')return null;if(Array.isArray(o)){for(const x of o){const r=dig(x);if(r)return r}return null}
if(o.offers){const f=Array.isArray(o.offers)?o.offers[0]:o.offers;if(f&&(f.price||f.lowPrice))return out(f.price||f.lowPrice,f.priceCurrency)}return o['@graph']?dig(o['@graph']):null};
for(const s of document.querySelectorAll('script[type="application/ld+json"]')){try{const r=dig(JSON.parse(s.textContent));if(r)return r}catch(e){}}
const m=n=>document.querySelector(`meta[property="${n}"],meta[name="${n}"]`)?.content;const a=m('product:price:amount')||m('og:price:amount');if(a)return out(a,m('product:price:currency')||m('og:price:currency'));
const i=document.querySelector('[itemprop=price]');return i?out(i.content||i.innerText,document.querySelector('[itemprop=priceCurrency]')?.content):null})()'''

PICK = r'''(() => {if(window.agoraPick&&window.agoraPick.stop)window.agoraPick.stop();const st={done:null};window.agoraPick=st;
const b=document.createElement('div');b.style.cssText='position:fixed;z-index:2147483647;pointer-events:none;border:3px solid #ff8f6b;border-radius:8px;background:rgba(255,143,107,.18);transition:all .08s';document.documentElement.appendChild(b);
const path=e=>{const out=[];while(e&&e.nodeType===1&&e!==document.documentElement){if(e.id&&!/\d{4,}/.test(e.id)&&document.querySelectorAll('#'+CSS.escape(e.id)).length===1){out.unshift('#'+CSS.escape(e.id));break}
let k=1,q=e;while(q=q.previousElementSibling)if(q.tagName===e.tagName)k++;out.unshift(e.tagName.toLowerCase()+':nth-of-type('+k+')');e=e.parentElement}return out.join(' > ')};
const over=ev=>{const r=ev.target.getBoundingClientRect();Object.assign(b.style,{left:r.x-3+'px',top:r.y-3+'px',width:r.width+'px',height:r.height+'px'})};
const hit=ev=>{ev.preventDefault();ev.stopImmediatePropagation();if(ev.type==='click'){st.done={path:path(ev.target),text:(ev.target.innerText||'').trim().slice(0,400)};st.stop()}};
const kinds=['pointerdown','mousedown','mouseup','pointerup','click'];st.stop=()=>{b.remove();document.removeEventListener('mouseover',over,true);kinds.forEach(k=>document.removeEventListener(k,hit,true));st.stop=null};
document.addEventListener('mouseover',over,true);kinds.forEach(k=>document.addEventListener(k,hit,true));return true})()'''
PICKED = '(() => window.agoraPick && window.agoraPick.done)()'
UNPICK = '(() => {if(window.agoraPick&&window.agoraPick.stop)window.agoraPick.stop();window.agoraPick=null})()'


def load():
    try:
        return [r for r in json.loads(CONF.read_text()) if isinstance(r, dict) and r.get('id') and str(r.get('url', '')).startswith(('http://', 'https://'))]
    except (OSError, ValueError, TypeError):
        return []


def write(rows):
    from nimbo_permisos import _atomic
    CONF.parent.mkdir(parents=True, exist_ok=True)
    _atomic(CONF, rows)


def add(url, title, kind, value, path='', every=6):
    rows = load()
    if len(rows) >= MOST:
        raise ValueError(f'Ya vigilas {MOST} webs. Quita alguna antes.')
    row = {'id': uuid.uuid4().hex[:10], 'url': url, 'titulo': title[:120], 'que': kind, 'trozo': path, 'cada': every, 'valor': str(value)[:20000], 'at': time.time(), 'fallos': 0, 'dice': ''}
    write([row] + [r for r in rows if not (r['url'] == url and r['que'] == kind and r.get('trozo') == path)])
    return row


def remove(ident):
    write([r for r in load() if r['id'] != ident])


def every(ident, hours):
    write([{**r, 'cada': hours} if r['id'] == ident else r for r in load()])


def due(now=None):
    now = now or time.time()
    return [r for r in load() if now - r.get('at', 0) >= max(1, r.get('cada', 6)) * HOUR - 60]


def script(row):
    """Lo que se pregunta a la página para saber cómo está."""
    if row['que'] == 'precio':
        return PRICE
    if row['que'] == 'trozo':
        return f'(() => {{const e=document.querySelector({json.dumps(row["trozo"])});return e?(e.innerText||"").trim().slice(0,4000):null}})()'
    import navegador_motor
    return navegador_motor.READ


def value(row, answer):
    """De lo que contesta la página a un texto que se pueda comparar, o None si no está."""
    if row['que'] == 'precio':
        return ' '.join(x for x in (str(answer.get('price', '')).strip(), str(answer.get('cur', '')).strip()) if x) if isinstance(answer, dict) and number(answer.get('price')) is not None else None
    if row['que'] == 'trozo':
        return ' '.join(answer.split()) if isinstance(answer, str) and answer.strip() else None
    rows = [str(r[1]).strip() for r in (answer or {}).get('rows') or [] if isinstance(r, (list, tuple)) and len(r) == 2] if isinstance(answer, dict) else []
    return '\n'.join(rows)[:20000] or None


def number(text):
    """1.299,00 € y 1,299.00 son lo mismo."""
    m = re.search(r'\d[\d.,\u00a0\u202f ]*', str(text or ''))
    if not m:
        return None
    s = re.sub(r'[\s\u00a0\u202f]', '', m[0]).strip('.,')
    comma, dot = s.rfind(','), s.rfind('.')
    if comma >= 0 and dot >= 0:
        s = s.replace('.', '').replace(',', '.') if comma > dot else s.replace(',', '')
    elif comma >= 0 or dot >= 0:
        sign = ',' if comma >= 0 else '.'
        head, _, tail = s.rpartition(sign)
        s = head.replace(sign, '') + ('' if len(tail) == 3 and sum(c == sign for c in s) >= 1 and head != '0' else '.') + tail
    with contextlib.suppress(ValueError):
        return float(s)
    return None


def money(text):
    return bool(re.search(r'[€$£]|\b(EUR|USD|GBP)\b', str(text)))


def tidy(n, like):
    sign = next((s for s, r in (('€', '€|EUR'), ('$', r'\$|USD'), ('£', '£|GBP')) if re.search(r, str(like))), '')
    return f'{n:,.2f}'.replace(',', ' ').replace('.', ',').replace(' ', '.') + (' ' + sign if sign else '')


def compare(row, new):
    """(hay que avisar, frase)"""
    old = row.get('valor', '')
    if new == old:
        return False, ''
    if row['que'] == 'precio' or money(old) and money(new) and len(old) < 60 and len(new) < 60:
        a, b = number(old), number(new)
        if a is not None and b is not None:
            if a == b:
                return False, ''
            return b < a, f'{"Baja" if b < a else "Sube"} de {tidy(a, old)} a {tidy(b, new)}'
    if row['que'] == 'trozo':
        return True, 'Ahora pone: ' + new[:160]
    extra = [x[2:] for x in difflib.ndiff(old.split('\n')[:400], new.split('\n')[:400]) if x.startswith('+ ') and len(x) > 14]
    return bool(extra), 'Hay algo nuevo: ' + extra[0][:160] if extra else ''


def seen(ident, new):
    """Apunta lo que se ha visto. Devuelve la frase si hay que avisar."""
    rows, said = load(), ''
    for r in rows:
        if r['id'] != ident:
            continue
        r['at'] = time.time()
        if new is None:
            r['fallos'] = r.get('fallos', 0) + 1
            if r['fallos'] == 4:
                said = 'No consigo ver lo que vigilabas. Puede que la página haya cambiado.'
        else:
            tell, phrase = compare(r, new)
            r['fallos'] = 0
            if phrase:
                r['dice'], r['cuando'] = phrase, time.time()
            r['valor'] = new[:20000]
            said = phrase if tell else ''
    write(rows)
    return said


def notify(title, text, url):
    """En otro proceso, que espera por si tocas «Abrir»."""
    subprocess.Popen(['/usr/bin/python', str(Path(__file__).resolve()), 'avisa', title, text, url], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def main():
    if len(sys.argv) == 5 and sys.argv[1] == 'avisa':
        import html
        with contextlib.suppress(subprocess.TimeoutExpired, OSError):
            out = subprocess.run(['notify-send', '-a', 'Navegador', '-i', 'org.nimbo.Navegador', '-h', 'string:desktop-entry:org.nimbo.Navegador', '-A', 'default=Abrir', '--', sys.argv[2][:80], html.escape(sys.argv[3][:200])], capture_output=True, text=True, timeout=900, check=False).stdout
            if out.strip() == 'default' and sys.argv[4].startswith(('http://', 'https://')):
                subprocess.Popen(['systemd-run', '--user', '--scope', '--quiet', '/usr/bin/python', str(Path(__file__).resolve().with_name('navegador.py')), sys.argv[4]], start_new_session=True)


if __name__ == '__main__':
    sys.path.append(str(Path.home() / '.local/share/taller'))
    main()
