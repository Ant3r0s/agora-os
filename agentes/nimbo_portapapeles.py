"""Portapapeles con memoria: busca lo que copiaste hace días. Apagado de fábrica; solo texto, solo en este PC, 30 días.

Los gestores de claves avisan a KDE y su contenido no llega aquí. Además se descarta lo que parece una contraseña, una clave, una tarjeta o un IBAN.
"""
import contextlib
import math
import os
import re
import sqlite3
import time
import unicodedata
from collections import Counter
from pathlib import Path

PATH = Path.home() / '.local/state/nimbo/portapapeles.db'
DAYS, MOST, LONG = 30, 3000, 20000
KEYS = re.compile(r'(?i)-----BEGIN|\b(sk|pk|rk)[-_](live|test|ant|proj|or)?[-_]?[a-z0-9_-]{16,}|\bgh[pousr]_\w{20,}|\bxox[a-z]-|\bAKIA[A-Z0-9]{12,}|\bAIza[\w-]{30,}|\beyJ[\w-]{15,}\.|\bglpat-|\b\d{8,10}:[\w-]{30,}|'
                  r'(contraseña|password|passwd|passphrase|token|secret|api[-_ ]?key|clave)\s*[:=]\s*\S')


def fold(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text.casefold()) if not unicodedata.combining(c))


def luhn(digits):
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d) * (2 if i % 2 else 1)
        total += n - 9 if n > 9 else n
    return total % 10 == 0


def secret(text):
    """¿Parece algo que no se debe guardar? Ante la duda, sí."""
    text = text.strip()
    if KEYS.search(text):
        return True
    for run in re.findall(r'(?:\d[ -]?){13,19}', text):
        digits = re.sub(r'\D', '', run)
        if 13 <= len(digits) <= 19 and luhn(digits):
            return True
    if re.search(r'\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}\b', text) or re.fullmatch(r'\d{4,8}', text):      # IBAN y códigos de un solo uso
        return True
    if re.search(r'\s', text) or not 6 <= len(text) <= 200 or re.match(r'(?i)(https?|ftp|file|mailto):|[/~.]|[a-z]:\\', text) or re.fullmatch(r'[\w.+-]+@[\w-]+(\.[\w-]+)+|#[0-9a-fA-F]{3,8}', text):
        return False
    kinds = sum(bool(re.search(k, text)) for k in (r'[a-zñáéíóú]', r'[A-ZÑÁÉÍÓÚ]', r'\d', r'[^\w\s.,-]'))
    count = Counter(text)
    chaos = -sum(n / len(text) * math.log2(n / len(text)) for n in count.values())
    return kinds >= 3 or kinds == 2 and len(text) >= 8 and bool(re.search(r'\d', text)) and chaos > 2.7 or len(text) >= 24 and chaos > 3.6 and '.' not in text and '/' not in text


@contextlib.contextmanager
def base():
    PATH.parent.mkdir(parents=True, exist_ok=True)
    new = not PATH.exists()
    db = sqlite3.connect(PATH, timeout=5)
    if new:
        os.chmod(PATH, 0o600)
    try:
        db.execute('CREATE TABLE IF NOT EXISTS copias(id INTEGER PRIMARY KEY, at REAL, texto TEXT UNIQUE, plano TEXT, veces INTEGER DEFAULT 1)')
        with db:
            yield db
    finally:
        db.close()


def keep(text, now=None):
    """Guarda un texto. Repetido, sube arriba. Devuelve si lo ha guardado."""
    text = (text or '').replace('\0', '')
    if len(text.strip()) < 2 or len(text) > LONG or secret(text):
        return False
    now = now or time.time()
    with base() as db:
        db.execute('INSERT INTO copias(at,texto,plano) VALUES(?,?,?) ON CONFLICT(texto) DO UPDATE SET at=excluded.at, veces=veces+1', (now, text, fold(text)))
        db.execute('DELETE FROM copias WHERE at<? OR id NOT IN (SELECT id FROM copias ORDER BY at DESC LIMIT ?)', (now - DAYS * 86400, MOST))
    return True


def search(query='', count=120):
    if not PATH.exists():
        return []
    words = fold(query).split()
    where = ' AND '.join("plano LIKE ? ESCAPE '\\'" for _ in words) or '1'
    args = ['%' + re.sub(r'([%_\\])', r'\\\1', w) + '%' for w in words]
    with base() as db:
        return [dict(zip(('id', 'at', 'texto', 'veces'), r)) for r in db.execute(f'SELECT id,at,texto,veces FROM copias WHERE {where} ORDER BY at DESC LIMIT ?', (*args, count))]


def forget(ident=None):
    if not PATH.exists():
        return
    with base() as db:
        db.execute('PRAGMA secure_delete=ON')
        db.execute('DELETE FROM copias WHERE id=?', (ident,)) if ident else db.execute('DELETE FROM copias')
