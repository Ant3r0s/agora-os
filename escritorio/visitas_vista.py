"""Láminas: los forasteros (tus agentes de fuera de Ágora) y lo que ha soñado la ciudad; y la línea de los sueños en Tu día."""
import time

from PyQt6.QtWidgets import QCheckBox, QHBoxLayout

import forasteros
import suenos
import vitral
import vitral_ciudad as ciudad
from maravillas_vista import Lamina
from nimbo_equipo import TEAM
from orquesta_vista import mini
from pedidos_vista import ago, label
from vitral_cielo import COLOR, WAITS
from vitral_piezas import Placa

MOON = '#a78bfa'


def window_of(hub, row):
    """La ventana donde está ese agente, si se puede saber."""
    names = ('claude',) if row['motor'] == 'claude' else ('codex', 'chatgpt')
    if row['desde'] != 'aplicación':
        return None
    return next((k for k, m in hub.native.clients.items() if any(n in str(m.get('app') or m.get('klass') or '').lower() for n in names)), None)


def lasted(since):
    n = max(0, int((time.time() - since) // 60))
    return 'ahora mismo' if n < 1 else f'hace {n} min' if n < 90 else f'hace {round(n / 60)} horas'


class Forasteros(Lamina):
    def __init__(self, screen):
        super().__init__(screen, 'forasteros', 'Tus agentes de fuera', '#7cc4f0', 'Los que abres en la aplicación de Claude, en la de ChatGPT o en una terminal. Cada uno es un globo sobre el edificio donde está trabajando.')

    def mark(self):
        return self.hub.outsiders, forasteros.conf(), int(time.time() // 60)

    def paint(self):
        self.empty()
        now = forasteros.conf()
        for row in self.hub.outsiders:
            where = ciudad.BY_ID[row['sitio']]['lugar'] if row['sitio'] in ciudad.BY_ID else 'La plaza'
            busy = row['estado'] != 'acabado'
            v = self.card(forasteros.title(row), '' if row['estado'] in WAITS else row['dice'] + (f'. Está en: {where}' if busy else ''), f"En {'su aplicación' if row['desde'] == 'aplicación' else 'una terminal' if row['desde'] == 'terminal' else 'un editor'}. "
                          + (f"Empezó {lasted(row['inicio'])}." if busy and row['inicio'] else f"Última señal, {lasted(row['visto'])}."), color=COLOR[row['motor']], alert=row['dice'] + '.' if row['estado'] in WAITS else '')
            if row['equipo']:
                v.addWidget(label('Con él: ' + ', '.join(TEAM[p].title.capitalize() if p in TEAM else 'Ayudante' for _i, p in row['equipo']) + '.'))
            key = window_of(self.hub, row)
            if key:
                self.foot(v, mini('Ir a su ventana', lambda k=key: self.hub.native.bring(k)))
        if not self.hub.outsiders:
            self.box.addWidget(label('Ahora mismo no hay ninguno.' if now['ver'] else 'Están escondidos.'))
        self.head('Cómo los quieres')
        for key, text in (('ver', 'Verlos en la ciudad'), ('avisar', 'Avisarme cuando uno me espere')):
            box = QCheckBox(text)
            box.setChecked(now[key])
            box.toggled.connect(lambda on, k=key: self.change(k, on))
            self.box.addWidget(box)
        self.box.addWidget(label('Solo miro en qué carpeta están, qué herramienta usan y si te esperan. Lo que habláis no se guarda ni sale de aquí, y no gasta cuota.', 'muted'))
        self.box.addStretch()

    def change(self, key, on):
        forasteros.conf(**{key: on})
        self.hub.visitors()


class Suenos(Lamina):
    def __init__(self, screen):
        super().__init__(screen, 'suenos', 'Lo que ha soñado la ciudad', MOON, 'Cada noche repasa lo que sabe de ti y te propone qué ordenar. Nada cambia hasta que tú lo dices.')

    def mark(self):
        got = suenos.load()
        return self.hub.dreams, got.get('hechas'), got.get('at'), got.get('activo')

    def act(self, work, said=''):
        try:
            work()
        except ValueError as error:
            self.toast(str(error))
        else:
            if said:
                self.toast(said)
        self.hub.dreamt()
        self.update_quota(None)

    def paint(self):
        self.empty()
        got = suenos.load()
        for r in self.hub.dreams:
            i, notes = r['id'], r['notas']
            if r['clase'] == 'choque':
                v = self.card(r['titulo'], r['porque'], color='#ff8f6b')
                for n in notes:
                    line = QHBoxLayout()
                    line.addWidget(label('«' + n['text'] + '»', 'pedidoTexto'), 1)
                    b = mini('Esta', lambda i=i, k=n['id']: self.act(lambda: suenos.settle(i, k), 'Hecho. Olvidada la otra.'))
                    b.setAccessibleName('Quedarme con: ' + n['text'])
                    line.addWidget(b)
                    v.addLayout(line)
                self.foot(v, mini('Valen las dos', lambda i=i: self.act(lambda: suenos.leave(i))))
                continue
            yes, no, said = {'repetido': ('Juntarlas', 'Dejar las dos', 'Juntadas.'), 'pasado': ('Olvidarlo', 'Guardarlo', 'Olvidado.'), 'habilidad': ('Olvidar la vieja', 'Dejar las dos', 'Olvidada.'),
                             'recordar': ('Recordarlo', 'No hace falta', 'Lo recordaré.')}[r['clase']]
            v = self.card(r['titulo'], *('«' + n['text'] + '»' for n in notes), '«' + r['texto'] + '»' if r.get('texto') else '', r['porque'], color='#1fbf83' if r['clase'] == 'recordar' else MOON)
            self.foot(v, mini(yes, lambda i=i, s=said: self.act(lambda: suenos.settle(i), s)), mini(no, lambda i=i: self.act(lambda: suenos.leave(i))))
        if not self.hub.dreams:
            n = got.get('miradas') or 0
            self.box.addWidget(label('Todavía no ha soñado. Lo hará esta noche, o en un rato si lleva más de un día sin hacerlo.' if not got.get('at') else 'Todo en orden: no hay nada que decidir.' if n else
                                     'Aún sé muy poco de ti, así que no había nada que ordenar. Dime «recuerda que…» en cualquier conversación y tendré con qué soñar.'))
        for d in reversed(got.get('hechas') or []):
            if d is (got.get('hechas') or [])[-1]:
                self.head('Lo que acabas de cambiar')
            text = d['puesta'] and 'Recuerdo: «' + d['puesta'] + '»' or d['quitadas'] and 'Olvidado: «' + '», «'.join(d['quitadas']) + '»' or 'Olvidada la habilidad «' + d.get('habilidad', '') + '»'
            v = self.card('', text)
            if not d.get('habilidad'):
                self.foot(v, mini('Deshacer', lambda i=d['id']: self.act(lambda: suenos.undo(i), 'Como estaba.')))
        self.head('El sueño')
        if got.get('at'):
            self.box.addWidget(label(f"El último: {ago(got['at'])}. Miró {got.get('miradas') or 0} cosas."))
        on = QCheckBox('Soñar cada noche')
        on.setChecked(got.get('activo') is not False)
        on.toggled.connect(lambda yes: (suenos.save(activo=yes), self.hub.dreamt()))
        self.box.addWidget(on)
        row = QHBoxLayout()
        row.addWidget(mini('Soñar ahora', lambda: self.act(lambda: suenos.dream(wise=False))))
        row.addWidget(mini('Todo lo que recuerdo', lambda: self.screen.page('mine')))
        row.addStretch()
        self.box.addLayout(row)
        self.box.addWidget(label('Todo se mira en este PC: sin internet y sin cuota. De noche, si hay memoria libre, ayuda la IA local grande; «Soñar ahora» va solo con reglas.', 'muted'))
        self.box.addStretch()


class Linea(Placa):
    """En Tu día, solo cuando la ciudad ha soñado algo que espera tu respuesta."""

    def __init__(self, screen):
        super().__init__('', MOON, 23, pad=(16, 8, 12, 8))
        self.screen = screen
        row = QHBoxLayout()
        row.setSpacing(8)
        self.text = label('')
        row.addWidget(self.text, 1)
        row.addWidget(vitral.small_button('Verlo', lambda: screen.open_compa('suenos'), 'Lo que ha soñado la ciudad'))
        self.box.addLayout(row)
        self.put(0)

    def put(self, n):
        self.setVisible(n > 0)
        self.text.setText('La ciudad ha soñado: ' + ('una cosa' if n == 1 else f'{n} cosas') + ' por decidir')


SHEETS = {'forasteros': Forasteros, 'suenos': Suenos}
