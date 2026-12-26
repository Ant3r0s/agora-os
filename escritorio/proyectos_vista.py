"""La lámina de los proyectos: la lista, y dentro de cada uno sus archivos, sus webs y sus conversaciones."""
import os
from pathlib import Path

from PyQt6 import sip
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QFileDialog, QPushButton

import casa
import hilo
import proyectos
import vitral_ciudad as ciudad
from maravillas_vista import Lamina
from orquesta_vista import mini
from pedidos_vista import ago, label

HERE = Path(__file__).resolve().parent


class Proyectos(Lamina):
    def __init__(self, screen):
        super().__init__(screen, 'proyecto', 'Tus proyectos', '#f2b13a', 'Cada proyecto levanta su edificio en la ciudad, y crece con lo que haces.', 'Pega aquí una web para guardarla en este proyecto')
        self.at, self.data, self.tips, self.sure, self.turn = None, None, None, '', 0
        self.input.returnPressed.connect(self.web)
        self.input.hide()
        self.slow = QTimer(self, interval=30000)
        self.slow.timeout.connect(self.read)
        self.slow.start()
        self.read()

    # ---------- leer ----------
    def show(self, ident=None):
        """Entrar en uno, o la lista."""
        if ident is not None:
            self.at, self.data, self.sure = ident or None, None, ''
            self.seen = None
            self.read()
            self.update_quota(None)
        super().show()

    def read(self):
        self.turn += 1
        turn, p = self.turn, proyectos.get(self.at) if self.at else None

        def got(value):
            if sip.isdeleted(self) or turn != self.turn or isinstance(value, Exception):
                return
            if p:
                self.data = value
            else:
                self.tips = value
            self.update_quota(None)
        self.hub.submit(f'proyecto-{turn}', (lambda: proyectos.look(p)) if p else proyectos.ideas, got)

    def mark(self):
        return self.at, self.data, self.tips, self.sure, proyectos.load()

    # ---------- pintar ----------
    def paint(self):
        self.empty()
        p = proyectos.get(self.at) if self.at else None
        self.input.setVisible(bool(p))
        self.note.setVisible(not p)
        self.one(p) if p else self.many()
        self.box.addStretch()

    def many(self):
        rows = proyectos.load()
        go = QPushButton('Levantar un proyecto…' if rows else 'Levantar mi primer proyecto…')
        go.setObjectName('primary')
        go.clicked.connect(lambda _=False: self.pick())
        self.box.addWidget(go)
        for p in rows:
            box = self.card(p['nombre'], short(p['carpeta']), color=p['color'])
            enter = mini('Entrar', lambda i=p['id']: self.show(i))
            self.foot(box, enter, mini('Carpeta', lambda p=p: self.folder(p)))
        tips = self.tips or []
        if tips:
            self.head('Pueden ser proyectos')
        for f in tips:
            box = self.card(os.path.basename(f), short(f), color='#8aa4a8')
            self.foot(box, mini('Levantar', lambda f=f: self.raise_one(f)))

    def one(self, p):
        self.box.addWidget(mini('‹ Todos los proyectos', lambda: self.show('')))
        d = self.data
        box = self.card(p['nombre'], short(p['carpeta']), color=p['color'], alert='La carpeta ya no está en su sitio.' if d and d['falta'] else '')
        if self.sure == p['id']:
            box.addWidget(label('¿Quitar el edificio? La carpeta y lo que hay dentro se quedan como están.'))
            self.foot(box, mini('Sí, quitarlo', lambda: self.drop(p)), mini('No', lambda: self.ask('')))
        else:
            self.foot(box, mini('Carpeta', lambda: self.folder(p)), mini('Terminal', lambda: self.hub.bridge.Terminal(p['carpeta'])),
                      mini('Pedir algo', lambda: self.talk(p), 'Claude trabajando en esta carpeta'), mini('Quitar', lambda: self.ask(p['id'])))
        if d is None:
            return self.box.addWidget(label('Mirando la carpeta…'))
        if d['charlas']:
            self.head('Conversaciones')
        for c in d['charlas'][:6]:
            box = self.card(c['texto'], ago(c['at']) + (f", {c['veces']} pedidos" if c['veces'] > 1 else ''), color='#ff8a63')
            self.foot(box, mini('Seguir', lambda c=c: self.hub.bridge.Charla(c['conv'])))
        if d['archivos']:
            self.head(f"Lo último que ha cambiado, de {d['cuantos']} archivos" if d['cuantos'] > 1 else 'Lo que hay')
        for at, f in d['archivos'][:8]:
            box = self.card(os.path.basename(f), f"{os.path.relpath(os.path.dirname(f), p['carpeta'])}, {ago(at)}".removeprefix('., '), color='#5a8df0')
            self.foot(box, mini('Abrir', lambda f=f: self.open_path(f)), mini('En su carpeta', lambda f=f: casa.show_in_folder(f)))
        self.head('Webs')
        if not p['webs']:
            self.box.addWidget(label('Ninguna todavía. Pega una arriba, o en el Navegador: menú, «Guardar en un proyecto».'))
        for w in p['webs']:
            box = self.card(w['titulo'], w['url'][:90], color='#25c0c8')
            self.foot(box, mini('Abrir', lambda w=w: self.browse([w['url']])), mini('Quitar', lambda w=w: (proyectos.drop_web(p['id'], w['url']), self.update_quota(None))))
        if len(p['webs']) > 1:
            self.box.addWidget(mini('Abrirlas todas', lambda: self.browse([w['url'] for w in p['webs'][:12]])))
        if d['origen']:
            self.head('De dónde salieron sus archivos')
        for r in d['origen'][:8]:
            box = self.card(r['archivo'], hilo.said(r), color='#9b6be0')
            self.foot(box, mini('Ir', lambda r=r: self.browse([r['ref']]) if r['kind'] == 'web' else self.mail(r['ref'])))
        return None

    # ---------- hacer ----------
    def ask(self, ident):
        self.sure = ident
        self.update_quota(None)

    def pick(self):
        folder = QFileDialog.getExistingDirectory(self, 'La carpeta del proyecto', str(Path.home()), QFileDialog.Option.ShowDirsOnly | QFileDialog.Option.DontUseNativeDialog)
        if folder and not sip.isdeleted(self):
            self.raise_one(folder)

    def raise_one(self, folder):
        try:
            p = proyectos.add(folder)
        except (ValueError, OSError) as error:
            return self.toast(str(error))
        self.hub.projects()
        self.toast(f"«{p['nombre']}» ya tiene edificio.")
        return self.show(p['id'])

    def drop(self, p):
        proyectos.remove(p['id'])
        self.hub.projects()
        self.show('')

    def web(self):
        url = self.input.text().strip()
        if url and '://' not in url:
            url = 'https://' + url
        if self.at and proyectos.add_web(self.at, url):
            self.input.clear()
            self.update_quota(None)
        else:
            self.toast('Eso no parece una dirección web.')

    def folder(self, p):
        casa.run(['/usr/bin/python', HERE / 'archivos.py', p['carpeta']])

    def browse(self, urls):
        self.hub.native.launch({'id': 'org.nimbo.Navegador.desktop', 'name': 'Navegador', 'argv': ['/usr/bin/python', str(HERE / 'navegador.py'), *urls], 'any_new': True}, self.screen)

    @staticmethod
    def mail(ident):
        import json
        casa.run(['/usr/bin/python', HERE / 'correo.py', '--orden', json.dumps({'abre': ident})])

    def talk(self, p, who='claude'):
        """Una conversación que trabaja en su carpeta."""
        import pedidos
        compa = self.screen.open_compa(who)
        if not hasattr(compa.session, 'conv'):
            return
        if compa.session.busy:
            return self.toast('Está trabajando en otra cosa. Espera a que termine.')
        compa.session.new() if hasattr(compa.session, 'new') else None
        pedidos.settle(compa.session, p['carpeta'])
        self.toast(f"Lo que pidas ahí se hará en «{p['nombre']}».")


def short(path):
    return str(path).replace(str(Path.home()), 'Carpeta personal', 1)


SHEETS = {'proyecto': Proyectos}
