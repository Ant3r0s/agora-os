"""Catálogo local de ajustes instalados. Sin servicios ni sondeos residentes."""
import configparser,re,subprocess,unicodedata
from functools import lru_cache
from pathlib import Path
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QWidget,QVBoxLayout,QLineEdit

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
from isla_lupa import ALIASES  # noqa: E402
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

SIGNS={'Internet y dispositivos':'web','Pantalla y sonido':'visor','Teclado, ratón y accesibilidad':'m_keyboard','Energía y portátil':'m_battery','Archivos y aplicaciones':'archivos','Seguridad y usuarios':'fortaleza',
 'Aspecto y ventanas':'m_palette','Mantenimiento y copias':'discos','Información técnica':'m_info'}
COLORS={'Internet y dispositivos':'#25c0c8','Pantalla y sonido':'#ff8f6b','Teclado, ratón y accesibilidad':'#f5b21d','Energía y portátil':'#7cc043','Archivos y aplicaciones':'#9b6be0','Seguridad y usuarios':'#4f7fd6',
 'Aspecto y ventanas':'#ee4f9b','Mantenimiento y copias':'#2fd3a0','Información técnica':'#8fb4bd'}

def rest():
 """Lo que todavía no tiene sitio en los Ajustes de Ágora: se abre en su ventana de siempre."""
 import propios
 return [r for r in catalog() if r['id'] not in propios.KCM]

def launch(screen,entry):
 # Solo se abre un módulo de los instalados, sin pasar por ninguna consola.
 if any(item['id']==entry['id'] for item in catalog()):screen.command_app(['kcmshell6',entry['id']],'org.kde.kcmshell6')

def tune(screen,part):screen.hub.bridge.Ir('ajustes:'+part)

def find(screen,text,limit=12):
 """Los ajustes que casan con unas palabras: primero los de Ágora. [(nombre, qué es, icono, abrir)]"""
 from ajustes_partes import PARTS
 words=normalize(text).split()
 done=[(p[1],'Ajustes',p[2],lambda k=p[0]:tune(screen,k)) for p in PARTS if all(w in normalize(p[1]+' '+p[4]) for w in words)]
 return done+[(r['name'],'Ajuste del sistema: '+r['description'] if r['description'] else 'Ajuste del sistema',SIGNS[r['group']],lambda e=r:launch(screen,e)) for r in rest() if matches(r,text)][:limit]

class ControlPC(QWidget):
 """Todos los ajustes: arriba los de Ágora; debajo, los raros, que aún usan la ventana del sistema."""
 def __init__(self,screen):
  super().__init__();self.screen=screen
  from vitral_piezas import column,label
  root=QVBoxLayout(self);root.setContentsMargins(0,0,0,0);root.setSpacing(10)
  root.addWidget(label('Todos los ajustes','title'))
  self.query=QLineEdit();self.query.setClearButtonEnabled(True);self.query.setAccessibleName('Buscar un ajuste');self.query.setPlaceholderText('Busca: wifi, letra, impresora, batería, micrófono…');root.addWidget(self.query)
  area,self.box=column(space=10);root.addWidget(area,1)
  self.wait=QTimer(self,singleShot=True,interval=130);self.wait.timeout.connect(self.fill);self.query.textChanged.connect(lambda _:self.wait.start());self.query.returnPressed.connect(self.first);self.open_=None;self.fill()
 def first(self):
  if self.query.text().strip() and self.open_:self.open_()
 def fill(self):
  from ajustes_partes import PARTS
  from paginas import wipe
  from vitral_piezas import label,tiles
  wipe(self.box);text=self.query.text().strip();self.open_=None;across=2 if self.width() and self.width()<760 else 3
  if text:
   rows=find(self.screen,text,30)
   if rows:self.open_=rows[0][3];self.box.addLayout(tiles([(n,d,'#7cc4f0',fn,sign) for n,d,sign,fn in rows],2,True)[0])
   else:self.box.addWidget(label(f'No hay ningún ajuste para «{text}». Prueba con otra palabra.','muted'))
   self.box.addStretch();return
  self.box.addLayout(tiles([(p[1],'',p[3],lambda k=p[0]:tune(self.screen,k),p[2]) for p in PARTS],across,True)[0])
  self.box.addWidget(label('Los que casi nunca se tocan','laminaTitulo'));self.box.addWidget(label('Estos se abren todavía en la ventana del sistema.','muted'))
  extra=rest()
  for group in [*GROUPS,'Información técnica']:
   rows=[(r['name'],'',COLORS[group],lambda e=r:launch(self.screen,e),SIGNS[group]) for r in extra if r['group']==group]
   if rows:self.box.addWidget(label(group,'eyebrow'));self.box.addLayout(tiles(rows,across,True)[0])
  self.box.addStretch()
