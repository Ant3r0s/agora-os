"""Catálogo local de ajustes instalados. Sin servicios ni sondeos residentes."""
import configparser,re,subprocess,unicodedata
from functools import lru_cache
from pathlib import Path
from PyQt6.QtCore import Qt,QSettings,QSize
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QLabel,QLineEdit,QComboBox,QPushButton,QListWidget,QListWidgetItem

GROUPS={
 'Internet y dispositivos':'networkmanagement bluetooth proxy mobile_hotspot printer_manager bolt kaccounts',
 'Pantalla y sonido':'kscreen pulseaudio nightlight nighttime audio_information',
 'Teclado, ratón y accesibilidad':'access keyboard keys mouse touchpad touchscreen tablet virtualkeyboard plasmakeyboard gamecontroller',
 'Energía y portátil':'powerdevilprofilesconfig mobile_power energyinfo',
 'Archivos y aplicaciones':'componentchooser filetypes desktoppaths baloofile device_automounter solid_actions app-permissions updates recentFiles',
 'Seguridad y usuarios':'screenlocker users firewall firmware_security sddm plasmalogin krdpserver',
 'Aspecto y ventanas':'colors icons cursortheme desktoptheme lookandfeel style fonts fontinst wallpaper animations kwindecoration kwin_effects kwinoptions kwinrules kwinscreenedges kwintabbox kwintouchscreen kwinxwayland workspace activities kwin_virtualdesktops splashscreen',
 'Mantenimiento y copias':'kup disks autostart kded smserver notifications soundtheme clock regionandlang',
}
ALIASES={
 'networkmanagement':'wifi internet conexión red vpn contraseña', 'touchpad':'trackpad panel táctil portátil gestos',
 'kscreen':'hdmi monitor resolución escala pantallas orientación', 'pulseaudio':'altavoces micrófono auriculares volumen sonido salida entrada',
 'access':'ver leer letra visión accesibilidad', 'powerdevilprofilesconfig':'batería ahorro suspensión tapa energía',
 'kup':'backup copia seguridad restaurar', 'autostart':'inicio arranque automático memoria ram',
 'kded':'servicios segundo plano memoria ram', 'disks':'disco ssd almacenamiento salud espacio',
 'screenlocker':'bloqueo contraseña privacidad', 'keys':'atajos combinaciones teclado',
 'componentchooser':'predeterminadas navegador correo', 'updates':'actualizar actualización software paquetes',
}
def normalize(text):return ''.join(c for c in unicodedata.normalize('NFKD',text.casefold()) if not unicodedata.combining(c))
def matches(entry,text):return all(word in entry['search'] for word in normalize(text).split())

@lru_cache(maxsize=1)
def catalog():
 try:
  result=subprocess.run(['kcmshell6','--list'],capture_output=True,text=True,timeout=4)
  if result.returncode:return ()
 except (OSError,subprocess.TimeoutExpired):return ()
 rows=[]
 for line in result.stdout.splitlines():
  match=re.match(r'^([A-Za-z0-9._-]+)\s+-\s+(.*)$',line)
  if not match:continue
  module,description=match.groups();short=module.removeprefix('kcm_');name=description;icon='preferences-system'
  desktop=Path('/usr/share/applications')/(module+'.desktop')
  if desktop.is_file():
   parser=configparser.ConfigParser(interpolation=None,strict=False);parser.optionxform=str
   try:
    parser.read(desktop,encoding='utf-8');entry=parser['Desktop Entry'];name=entry.get('Name[es]',entry.get('Name',description));description=entry.get('Comment[es]',entry.get('Comment',description));icon=entry.get('Icon',icon)
   except (OSError,configparser.Error,KeyError):pass
  group=next((group for group,keys in GROUPS.items() if short in keys.split()),'Información técnica')
  rows.append({'id':module,'name':name,'description':description,'icon':icon,'group':group,'search':normalize(' '.join([name,description,group,module,ALIASES.get(short,'')]))})
 return tuple(sorted(rows,key=lambda entry:normalize(entry['name'])))

def launch(screen,entry):
 # Only a module from the enumerated installed catalogue can be launched; no shell.
 if any(item['id']==entry['id'] for item in catalog()):screen.command_app(['kcmshell6',entry['id']],'org.kde.kcmshell6')

class ControlPC(QWidget):
 def __init__(self,screen):
  super().__init__();self.screen=screen;self.settings=QSettings('Ágora','ControlPC');self.entries=catalog()
  layout=QVBoxLayout(self);layout.setContentsMargins(0,0,0,0);layout.setSpacing(8)
  top=QHBoxLayout();layout.addLayout(top);title=QLabel('Control del PC');title.setObjectName('title');top.addWidget(title);top.addStretch()
  full=QPushButton('Todos los ajustes de KDE');full.clicked.connect(lambda:screen.command_app(['systemsettings'],'systemsettings'));top.addWidget(full)
  note=QLabel('Encuentra una opción sin recordar comandos. Los ajustes se abren en esta pantalla.');note.setWordWrap(True);layout.addWidget(note)
  quick=QHBoxLayout();layout.addLayout(quick)
  for text,fn in [('Rutinas y permisos',lambda:screen.page('routines')),('Aplicaciones',lambda:screen.page('apps')),('Archivos',lambda:screen.command_app(['dolphin','--new-window',str(Path.home())],'org.kde.dolphin')),('Avisos',lambda:screen.page('notifications')),('Liberar RAM',screen.ram_menu)]:
   button=QPushButton(text);button.clicked.connect(fn);quick.addWidget(button)
  media=QHBoxLayout();layout.addLayout(media)
  for text,args in [('Volumen −',['wpctl','set-volume','@DEFAULT_AUDIO_SINK@','5%-']),('Volumen +',['wpctl','set-volume','@DEFAULT_AUDIO_SINK@','5%+','--limit','1']),('Silenciar',['wpctl','set-mute','@DEFAULT_AUDIO_SINK@','toggle']),('Brillo −',['brightnessctl','set','10%-']),('Brillo +',['brightnessctl','set','+10%']),('⏯ Música',['playerctl','play-pause'])]:
   button=QPushButton(text);button.clicked.connect(lambda _,a=args:subprocess.Popen(a,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL));media.addWidget(button)
  filters=QHBoxLayout();layout.addLayout(filters);self.query=QLineEdit();self.query.setPlaceholderText('Busca: wifi, trackpad, HDMI, batería, copias, micrófono…');filters.addWidget(self.query,1)
  self.group=QComboBox();self.group.addItems(['Todas las categorías','★ Favoritos',*GROUPS,'Información técnica']);filters.addWidget(self.group)
  self.results=QListWidget();self.results.setStyleSheet('QListWidget::item:selected {color:#243d55;background:#dceef9;border:1px solid #86b8d7;}');self.results.setIconSize(QSize(26,26));self.results.setSpacing(3);layout.addWidget(self.results,1)
  self.detail=QLabel();self.detail.setWordWrap(True);self.detail.setMinimumHeight(40);layout.addWidget(self.detail)
  bottom=QHBoxLayout();layout.addLayout(bottom);self.count=QLabel();bottom.addWidget(self.count);bottom.addStretch();self.star=QPushButton('☆ Favorito');bottom.addWidget(self.star);self.open_button=QPushButton('Abrir ajuste');self.open_button.setObjectName('primary');bottom.addWidget(self.open_button)
  self.query.textChanged.connect(self.fill);self.group.currentTextChanged.connect(self.fill);self.results.currentItemChanged.connect(self.selected);self.results.itemActivated.connect(self.open);self.query.returnPressed.connect(self.open);self.open_button.clicked.connect(self.open);self.star.clicked.connect(self.favorite)
  self.fill()
 def favorites(self):return set(self.settings.value('favoritos',['kcm_networkmanagement','kcm_kscreen','kcm_pulseaudio','kcm_touchpad'],type=list))
 def fill(self,*_):
  previous=self.current();self.results.clear();favorites=self.favorites();group=self.group.currentText()
  for index,entry in enumerate(self.entries):
   if not matches(entry,self.query.text()):continue
   if group=='★ Favoritos' and entry['id'] not in favorites:continue
   if group not in ('Todas las categorías','★ Favoritos') and group!=entry['group']:continue
   item=QListWidgetItem(QIcon.fromTheme(entry['icon']),('★  ' if entry['id'] in favorites else '')+entry['name']+'   ·   '+entry['group']);item.setData(Qt.ItemDataRole.UserRole,index);item.setToolTip(entry['description']);self.results.addItem(item)
   if previous and entry['id']==previous['id']:self.results.setCurrentItem(item)
  if self.results.currentRow()<0 and self.results.count():self.results.setCurrentRow(0)
  self.count.setText(f'{self.results.count()} de {len(self.entries)} ajustes instalados');self.selected()
 def current(self):
  item=self.results.currentItem();return self.entries[item.data(Qt.ItemDataRole.UserRole)] if item else None
 def selected(self,*_):
  entry=self.current();self.detail.setText(entry['description'] if entry else 'No hay coincidencias. Prueba otra palabra o abre todos los ajustes de KDE.');self.star.setEnabled(bool(entry));self.open_button.setEnabled(bool(entry));self.star.setText('★ Quitar favorito' if entry and entry['id'] in self.favorites() else '☆ Favorito')
 def favorite(self):
  entry=self.current()
  if entry:
   favorites=self.favorites();favorites.symmetric_difference_update({entry['id']});self.settings.setValue('favoritos',sorted(favorites));self.fill()
 def open(self,*_):
  entry=self.current()
  if entry:launch(self.screen,entry)
 def showEvent(self,event):self.fill();super().showEvent(event)
