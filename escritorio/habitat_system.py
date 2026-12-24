"""The Hábitat system landing page, backed by the existing controls."""
from functools import partial
from pathlib import Path
from PyQt6.QtWidgets import QFrame, QGridLayout, QLabel, QPushButton, QVBoxLayout, QWidget
from PyQt6.QtCore import Qt


class SystemPage(QWidget):
    def __init__(self, screen):
        super().__init__()
        outer=QVBoxLayout(self)
        outer.setContentsMargins(0,0,0,0)
        card=QFrame()
        card.setObjectName('card')
        layout=QVBoxLayout(card)
        layout.setContentsMargins(24,22,24,24)
        layout.setSpacing(11)
        kicker=QLabel('SISTEMA');kicker.setObjectName('eyebrow')
        title=QLabel('Todo sigue a mano.');title.setObjectName('title')
        layout.addWidget(kicker);layout.addWidget(title)
        grid=QGridLayout();grid.setSpacing(10);layout.addLayout(grid)
        def kcm(name):
            screen.command_app(['kcmshell6',name],'org.kde.kcmshell6')
        tiles=[
            ('Pantallas','Distribución, escala y resolución',partial(kcm,'kcm_kscreen')),
            ('Red y Bluetooth','Conexiones y dispositivos',lambda:screen.page('settings_catalogue')),
            ('Sonido y voz','Salida, micrófono y volumen',partial(kcm,'kcm_pulseaudio')),
            ('Archivos y almacenamiento','Carpetas y proyectos',lambda:screen.command_app(['dolphin','--new-window',str(Path.home())],'org.kde.dolphin')),
            ('Recursos y procesos','Memoria y trabajos',screen.ram_menu),
            ('Permisos de Ágora','Accesos del asistente',lambda:screen.page('routines')),
            ('Rutinas','Trabajo, Presentación y Ahorro',lambda:screen.page('routines')),
            ('Sesión y recuperación','Bloqueo y opciones de energía',screen.session_menu),
        ]
        for index,(name,subtitle,action) in enumerate(tiles):
            button=QPushButton(name+'\n'+subtitle)
            button.setObjectName('habitatTile')
            button.setMinimumHeight(57 if screen.compact else 70)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _,callback=action:callback())
            grid.addWidget(button,index//2,index%2)
        catalogue=QPushButton('Todos los ajustes ↗')
        catalogue.clicked.connect(lambda:screen.page('settings_catalogue'))
        layout.addWidget(catalogue,alignment=Qt.AlignmentFlag.AlignLeft)
        outer.addWidget(card)
        outer.addStretch(1)
