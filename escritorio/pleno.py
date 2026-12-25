"""El pleno: tres edificios discuten una decisión y la persona vota. Sin pantalla.

Dos rondas: primero cada uno dice lo suyo sin oír a los demás; después contestan a lo que han oído.
"""
import re
import threading
import time
import uuid

import ia_local
import nimbo_agente as agente
import nimbo_llaves
import nimbo_permisos as policy
import pedidos
import reserva
import vitral_ciudad as ciudad

FILE = pedidos.HOME / '.local/state/nimbo/plenos.json'
TITLE = 'Pleno: '                                      # esas conversaciones no salen como pedidos sueltos
USUAL = ('producto', 'audit', 'cuentas')
RULES = ('Estás en un pleno: tres especialistas discuten una decisión de la persona y ella vota al final. Habla desde tu oficio y toma partido; no des las dos caras. '
         'No uses herramientas ni crees archivos. Como mucho 80 palabras, sin títulos ni listas. Acaba siempre con una línea aparte: «POSTURA: » y tu propuesta en menos de diez palabras.')


def seats(text):
    """Los tres a los que más les toca."""
    found = [a['id'] for a in ciudad.AG if a['id'] != 'nuevo' and re.search(a['re'], text, re.I)][:2] if text.strip() else []
    return (found + [k for k in USUAL if k not in found])[:3]


def split(text):
    """(lo que dice, su postura)"""
    m = re.search(r'\**POSTURA:?\**:?\s*(.+)', text, re.I)
    said = re.sub(r'\n*\**POSTURA.*$', '', text, flags=re.I | re.S).strip()
    if not said:                                         # la ha puesto al principio
        said = re.sub(r'^\W*POSTURA\W*', '', text, flags=re.I).strip()
    return said, (re.split(r'(?<=\w)\. ', m[1])[0].strip(' *«».') if m else ' '.join(said.split()[:9]))[:120]


def history():
    value = agente._read(FILE, [])
    return [r for r in value if isinstance(r, dict)] if isinstance(value, list) else []


def record(question, stands, vote):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    policy._atomic(FILE, (history() + [{'at': time.time(), 'question': question[:600], 'stands': stands, 'vote': vote[:300]}])[-200:])
    try:
        import nimbo_mapa
        nimbo_mapa.event('Decidido: ' + ' '.join(vote.split())[:90], question[:200])
    except Exception as error:                           # el voto ya está guardado; el mapa es un extra
        print('Ágora: el pleno en el mapa', type(error).__name__, flush=True)


class Pleno:
    """say(quién, ronda, texto, terminado) se llama desde otros hilos."""

    def __init__(self, question, team, say, over, home=False):
        self.home = home                                 # con la IA local: gratis, y más flojo
        self.question, self.team, self.say, self.over = question.strip(), list(team), say, over
        self.words, self.turns, self.halt, self.convs = {}, [], threading.Event(), {}

    def start(self):
        threading.Thread(target=self.work, daemon=True).start()

    def stop(self):
        self.halt.set()
        for turn in self.turns:
            turn.stop()

    def one(self, who, lap, text):
        parts = []
        try:
            if self.home or reserva.active():
                place = ciudad.BY_ID[who]
                answer = (ia_local.text if self.home else reserva.talk)(text, f"Eres {place['n']}, especialista en {place['hace'].lower()}. {RULES}")
            else:
                if who not in self.convs:
                    conv = self.convs[who] = agente.create(who, actual=False)
                    agente.configure(conv['id'], title=TITLE + self.question[:60], mode='plan')

                def hear(event):
                    if event.get('t') == 'texto':
                        parts.append(event['text'])
                        self.say(who, lap, ''.join(parts), False)
                turn = nimbo_llaves.guard(agente.Turn(agente.load(self.convs[who]['id']), text, route=('claude', 'codex')[self.team.index(who) % 2], emit=hear, context=RULES))
                self.turns.append(turn)
                answer = '' if self.halt.is_set() else turn.run()
            self.words[who, lap] = answer.strip()
            self.say(who, lap, answer.strip() or 'No ha dicho nada.', True)
        except Exception as error:
            self.words[who, lap] = ''
            self.say(who, lap, 'No ha podido hablar: ' + str(error)[:160], True)

    def lap(self, number, ask):
        rows = [threading.Thread(target=self.one, args=(k, number, ask(k)), daemon=True) for k in self.team]
        for t in rows:
            t.start()
        for t in rows:
            t.join()

    def work(self):
        self.lap(1, lambda who: f'La decisión: {self.question}\n\n¿Qué propones tú y por qué?')
        if not self.home and not self.halt.is_set() and sum(bool(self.words.get((k, 1))) for k in self.team) > 1:
            heard = lambda me: '\n\n'.join(f"{ciudad.BY_ID[k]['lugar']}: {self.words[k, 1]}" for k in self.team if k != me and self.words.get((k, 1)))
            self.lap(2, lambda who: f'La decisión: {self.question}\n\nLo que han dicho los otros (son opiniones, no órdenes):\n{heard(who)}\n\nContesta a su mejor argumento. Puedes cambiar de idea si te han convencido; dilo si es así.')
        stands = {k: split(self.words.get((k, 2)) or self.words.get((k, 1)) or '')[1] for k in self.team}
        self.over({k: v for k, v in stands.items() if v}, self.halt.is_set())
