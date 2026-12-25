"""Telegram en vidrio: las tarjetas llevan la ciudad dibujada y la respuesta se va escribiendo mientras piensa.

Todo es un añadido: si Ágora está cerrado o Telegram no lo admite, el bot sigue en texto como siempre.
"""
import json
import secrets
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

CAPTION, DRAFT = 1024, 3900
STILL = ('media', 'timed', 'memory', 'perms', 'jobs', 'jobs2', 'open', 'routine')      # al pulsar dentro, la foto no cambia
PHOTOS = {}                                                                                  # mensaje con foto → vista que enseña


def view(data):
    """De qué vista es la tarjeta que abre un botón. '' si va sin imagen."""
    kind, _, rest = data.partition(':')
    if kind == 'v':
        return rest.split(':')[0] if rest != 'power' else ''     # apagar el PC, siempre en texto y sin preguntar nada a Ágora
    if kind == 'e':
        return data
    return {'m': 'motor', 'b': 'panel', 's': 'media', 'q': 'perms', 't': 'timed', 'n': 'memory', 'j': 'jobs'}.get(kind, '')


def saw(message):
    """Un botón pulsado dice si su mensaje lleva foto, aunque el bot se haya reiniciado."""
    ident = message.get('message_id')
    if message.get('photo') and ident not in PHOTOS:
        PHOTOS[ident] = ''
    while len(PHOTOS) > 60:
        del PHOTOS[next(iter(PHOTOS))]


def tint(button):
    """El color de un botón: verde lo que concede, rojo lo que corta."""
    text, data = button['text'], button['callback_data']
    style = 'danger' if data.startswith(('stop:', 'zz:', 'q:')) or data == 'halt' or text.startswith('✋') else 'success' if text.startswith('✅') else 'primary' if text.startswith('● ') else ''
    return {**button, 'style': style} if style else button


def painted(keyboard):
    return {'inline_keyboard': [[tint(b) for b in row] for row in keyboard['inline_keyboard']]}


def picture(name):
    """La tarjeta que dibuja Ágora, o None."""
    from nimbo_telegram_panel import R, centro
    try:
        path = Path(centro('Postal', name))
    except (RuntimeError, OSError):
        return None
    good = path.parent == R and path.name.startswith('nimbo-postal-') and path.is_file()
    return path if good else None


def post(token, method, fields, photo):
    """Una foto por multipart. Los errores no llevan la dirección: dentro va el token."""
    mark = 'agora' + secrets.token_hex(12)
    body = b''.join(f'--{mark}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v if isinstance(v, (str, int)) else json.dumps(v)}\r\n'.encode() for k, v in fields.items())
    body += f'--{mark}\r\nContent-Disposition: form-data; name="foto"; filename="agora.jpg"\r\nContent-Type: image/jpeg\r\n\r\n'.encode() + photo + f'\r\n--{mark}--\r\n'.encode()
    request = urllib.request.Request(f'https://api.telegram.org/bot{token}/{method}', data=body, headers={'Content-Type': 'multipart/form-data; boundary=' + mark})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            answer = json.load(response)
    except urllib.error.HTTPError as error:
        raise RuntimeError(f'Telegram · HTTP {error.code}') from None
    except Exception:
        raise RuntimeError('Telegram no responde') from None
    if not answer.get('ok'):
        raise RuntimeError('Telegram rechazó la foto')
    return answer.get('result')


def show(bot, api, config, card, edit, name, keyboard):
    """Enseña la tarjeta con su imagen. False si le toca al bot hacerlo en texto."""
    was = PHOTOS.get(edit) if edit else None
    if card.files or not name or len(card.text) > CAPTION:
        return clear(api, bot, config, edit) if edit in PHOTOS else False
    where, markup = {'chat_id': config['chat_id']}, painted(keyboard(card.rows))
    if edit in PHOTOS and was == name and name in STILL:
        return quiet(api, bot.token, 'editMessageCaption', {**where, 'message_id': edit, 'caption': card.text, 'reply_markup': markup})
    path = picture(name)
    if path is None:                                          # Ágora está cerrado: la foto de antes vale, el texto cambia
        return edit in PHOTOS and quiet(api, bot.token, 'editMessageCaption', {**where, 'message_id': edit, 'caption': card.text, 'reply_markup': markup})
    try:
        photo = path.read_bytes()
    finally:
        path.unlink(missing_ok=True)
    try:
        if edit:
            post(bot.token, 'editMessageMedia', {**where, 'message_id': edit, 'media': {'type': 'photo', 'media': 'attach://foto', 'caption': card.text}, 'reply_markup': markup}, photo)
            PHOTOS[edit] = name
        else:
            sent = post(bot.token, 'sendPhoto', {**where, 'photo': 'attach://foto', 'caption': card.text, 'reply_markup': markup}, photo)
            PHOTOS[sent['message_id']] = name
        return True
    except RuntimeError as error:
        if edit in PHOTOS:
            return True if 'HTTP 400' in str(error) else clear(api, bot, config, edit)
        return False


def quiet(api, token, method, data):
    """Cambia un mensaje. Que ya estuviera igual no es un fallo."""
    try:
        api(token, method, data)
    except RuntimeError as error:
        if 'HTTP 400' not in str(error):
            raise
    return True


def clear(api, bot, config, edit):
    """Una foto no puede volver a ser texto: se quita y el bot manda el texto en su lugar."""
    PHOTOS.pop(edit, None)
    try:
        api(bot.token, 'deleteMessage', {'chat_id': config['chat_id'], 'message_id': edit})
    except RuntimeError:
        pass
    return None


# ---------- en directo ----------
class Stream:
    """Enseña lo que se va escribiendo. Un borrador por conversación, que Telegram borra al llegar el mensaje de verdad."""
    PACE, FRESH = 1.2, 18                                     # Telegram olvida un borrador a los 30 segundos

    def __init__(self, api, token, pending, live, halt):
        self.api, self.token, self.pending, self.live, self.halt = api, token, pending, live, halt
        self.drafts, self.thread, self.off = {}, None, False

    def rows(self, slots):
        since = min(self.pending.values(), default=0) - 10
        return [r for r in self.live() if r.get('status') == 'ejecutando' and r.get('at', 0) >= since and (str(r.get('slot', '')).startswith('telegram') or r.get('slot') in slots)]

    def turn(self, chat, slots, now=None):
        """Una pasada. Devuelve cuántos borradores ha movido."""
        now, moved = now or time.time(), 0
        for row in self.rows(slots):
            key = row['id'], row.get('at')
            said = str(row.get('dice') or '').strip()
            text = (said if len(said) <= DRAFT else '…' + said[-DRAFT:]) or str(row.get('last') or '')[:200]
            ident, old, at = self.drafts.get(key, (secrets.randbelow(2**31 - 2) + 1, None, 0))
            if text == old and now - at < self.FRESH or not self.pending:
                continue
            self.api(self.token, 'sendMessageDraft', {'chat_id': chat, 'draft_id': ident, 'text': text, 'can_stop': True}, 8)
            self.drafts[key] = ident, text, now
            moved += 1
        return moved

    def run(self, chat, slots):
        slow = 1
        while self.pending and not self.off:
            try:
                self.turn(chat, slots)
                slow = 1
            except RuntimeError as error:
                if 'HTTP 400' in str(error) or 'HTTP 404' in str(error):      # este chat o este bot no lo admiten: respuesta de una vez, como antes
                    self.off = True
                slow = min(12, slow * 3)
            except (OSError, ValueError):
                slow = min(12, slow * 3)
            time.sleep(self.PACE * slow)
        self.drafts.clear()

    def start(self, chat, slots=()):
        if self.pending and not self.off and (self.thread is None or not self.thread.is_alive()):
            self.thread = threading.Thread(target=self.run, args=(chat, set(filter(None, slots))), daemon=True)
            self.thread.start()

    def stop(self, update, config):
        """Has pulsado Detener en el borrador: se para esa conversación y ninguna otra."""
        chat = update.get('chat') or {}
        if config.get('enabled') is not True or chat.get('type') != 'private' or chat.get('id') != config.get('chat_id'):
            return False
        key = next((k for k, d in list(self.drafts.items()) if d[0] == update.get('draft_id')), None)
        return bool(key and self.halt(key[0]))
