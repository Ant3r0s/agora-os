"""Rutinas reversibles y controles propios de Ágora; sin demonios adicionales."""
import json,subprocess,time
from pathlib import Path
from PyQt6.QtCore import QSettings,QTimer,QMetaType
from PyQt6.QtDBus import QDBusMessage,QDBusArgument
from PyQt6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QTabWidget,QCheckBox,QFrame
import nimbo_permisos as permisos
PRESETS={
 'trabajo':('Trabajo','Perfil equilibrado · brillo 80 % · actividad normal','balanced',80),
 'presentacion':('Presentación','Brillo 90 % · sin bloqueo automático ni reposo por inactividad','balanced',90),
 'ahorro':('Ahorro','Brillo 55 % · menos animaciones y consultas de fondo','power-saver',55),
}
STATE=Path.home()/'.config/nimbo/rutina.json'
def command(args):
 result=subprocess.run(args,capture_output=True,text=True,timeout=6)
 if result.returncode:raise RuntimeError('No se pudo aplicar '+args[0]+': '+result.stderr.strip()[:140])
 return result.stdout.strip()
class Backend:
 def snapshot(self):
  settings=QSettings('Ágora','Apariencia')
  try:profile=command(['powerprofilesctl','get'])
  except (OSError,RuntimeError,subprocess.TimeoutExpired):profile=None
  try:brightness=int(command(['brightnessctl','get']));maximum=int(command(['brightnessctl','max']))
  except (OSError,RuntimeError,ValueError,subprocess.TimeoutExpired):brightness=maximum=None
  return {'profile':profile,'brightness':brightness,'maximum':maximum,'motion':settings.value('animar_ciudad',True,type=bool)}
 def set(self,key,value):
  if key=='profile':command(['powerprofilesctl','set',value])
  elif key=='brightness':command(['brightnessctl','set',str(value)])
  elif key=='motion':
   settings=QSettings('Ágora','Apariencia');settings.setValue('animar_ciudad',value);settings.sync()
  else:raise ValueError('Ajuste desconocido')
class Routines:
 def __init__(self,hub,backend=None,path=None):
  self.hub=hub;self.backend=backend or Backend();self.path=path or STATE;self.cookies={};self.busy=False;self.message='Sin rutina activa';self.last_ok=True
  try:
   data=json.loads(self.path.read_text());self.state=data if data.get('active') in PRESETS and isinstance(data.get('baseline'),dict) else {}
  except (OSError,ValueError,AttributeError):self.state={}
  if self.active=='presentacion':QTimer.singleShot(1000,self.resume_inhibitions)
 @property
 def active(self):return self.state.get('active')
 @property
 def saving(self):return self.active=='ahorro' or getattr(self.hub,'gaming',False)
 def write(self):permisos._atomic(self.path,self.state)
 def rpc(self,service,path,interface,method,args):
  msg=QDBusMessage.createMethodCall(service,path,interface,method);msg.setArguments(args);reply=self.hub.bus.call(msg,timeout=3000)
  if reply.type()==QDBusMessage.MessageType.ErrorMessage:raise RuntimeError('KDE: '+reply.errorMessage()[:120])
  return reply.arguments()[0] if reply.arguments() else None
 def inhibit(self,enabled):
  endpoints={
   'reposo':('org.kde.Solid.PowerManagement','/org/freedesktop/PowerManagement/Inhibit','org.freedesktop.PowerManagement.Inhibit'),
   'bloqueo':('org.freedesktop.ScreenSaver','/ScreenSaver','org.freedesktop.ScreenSaver')}
  try:
   for key,args in endpoints.items():
    if enabled and key not in self.cookies:self.cookies[key]=int(self.rpc(*args,'Inhibit',['Ágora','Rutina Presentación activa']))
    elif not enabled and key in self.cookies:
     self.rpc(*args,'UnInhibit',[QDBusArgument(self.cookies[key],QMetaType.Type.UInt.value)]);del self.cookies[key]
  except Exception:
   if enabled:
    for key,cookie in list(self.cookies.items()):
     try:self.rpc(*endpoints[key],'UnInhibit',[QDBusArgument(cookie,QMetaType.Type.UInt.value)]);del self.cookies[key]
     except Exception:pass
   raise
 def resume_inhibitions(self):
  try:self.inhibit(True);self.message='Presentación recuperada; bloqueo manual disponible'
  except Exception as error:self.message='Presentación sin inhibición: '+str(error);self.last_ok=False
 def sync_visuals(self):
  from ciudad import City
  motion=QSettings('Ágora','Apariencia').value('animar_ciudad',True,type=bool)
  for window in self.hub.windows:
   window.orb.low_power=self.saving
   if getattr(window,'glass',None):window.glass.saving=self.saving
   if self.saving:window.orb.timer.stop()
   elif window.orb.isVisible() and not window.orb.timer.isActive():window.orb.timer.start()
   for city in window.findChildren(City):
    city.motion=motion;city.timer.start(250) if motion else city.timer.stop();city.update()
   if hasattr(window,'routine_button'):window.routine_button.setText('Rutinas y permisos'+(' · '+PRESETS[self.active][0] if self.active else ''))
   if 'routines' in window.pages:window.pages['routines'].refresh()
 def request(self,name):
  if name not in (*PRESETS,'restaurar'):return
  if self.busy:return
  self.busy=True;self.message='Aplicando cambios…';self.sync_visuals()
  def work():
   previous=self.backend.snapshot();old=self.state.copy();changed=[]
   try:
    if name=='restaurar':
     if not old:return {'ok':True,'message':'No hay cambios pendientes de restaurar'}
     target=old['baseline'];expected=old.get('applied',{});skipped=[]
    else:
     label,_,profile,brightness=PRESETS[name]
     target={'profile':profile if previous['profile'] else None,'brightness':round(previous['maximum']*brightness/100) if previous['maximum'] else None,'motion':old.get('baseline',previous)['motion'] if name=='trabajo' else False};expected=previous;skipped=[]
     self.state={'active':name,'baseline':old.get('baseline',previous),'applied':target,'at':time.time()};self.write()
    for key in ('profile','brightness','motion'):
     value=target.get(key)
     if value is None:continue
     if name=='restaurar' and previous[key]!=expected.get(key):skipped.append(key);continue
     if previous[key]!=value:self.backend.set(key,value);changed.append(key)
    self.inhibit(name=='presentacion')
    if name=='restaurar':self.state={};self.write()
    message=('Estado anterior restaurado' if name=='restaurar' else PRESETS[name][0]+' activado')
    if skipped:message+=' · conservados tus cambios posteriores: '+', '.join(skipped)
    if previous['profile'] is None:message+=' · perfil de energía no disponible'
    if previous['brightness'] is None:message+=' · brillo no disponible'
    return {'ok':True,'message':message}
   except Exception as error:
    failures=[]
    for key in reversed(changed):
     try:self.backend.set(key,previous[key])
     except Exception:failures.append(key)
    self.state=old
    try:self.inhibit(old.get('active')=='presentacion')
    except Exception:failures.append('inhibición')
    try:self.write()
    except Exception:failures.append('guardar estado')
    return {'ok':False,'message':'No se completó: '+str(error)[:160]+(' · revisar '+', '.join(failures) if failures else ' · cambios deshechos')}
  def done(result):
   self.busy=False;self.last_ok=result['ok'];self.message=result['message'];self.sync_visuals()
   for window in self.hub.windows:window.toast('Rutinas',self.message)
  self.hub.submit('rutina',work,done)

def sync_microphone(hub):
 def work():
  allowed=permisos.policy()['microfono']
  units=['start','taller-oido.service'] if allowed else ['stop','taller-oido.service','nimbo-voz.service']
  try:
   subprocess.run(['systemctl','--user',*units],check=True,capture_output=True,timeout=8)
   return {'allowed':allowed,'ok':True}
  except (OSError,subprocess.SubprocessError):return {'allowed':allowed,'ok':False}
 def done(result):
  hub.state.setdefault('services',{})['taller-oido']='active' if result['allowed'] and result['ok'] else 'inactive' if result['ok'] else 'error'
  if permisos.policy()['microfono']!=result['allowed']:sync_microphone(hub)
  elif not result['ok']:
   for window in hub.windows:window.toast('Micrófono','La política está guardada, pero no se pudo cambiar el servicio. Revisa Control del PC.')
  for window in hub.windows:
   if 'routines' in window.pages:window.pages['routines'].refresh()
 hub.submit('permiso-microfono',work,done)

def permission_change(hub,key,value):
 # Persistir primero: incluso otros procesos comprueban la política antes del siguiente paso.
 permisos.set_permission(key,value)
 if key=='microfono':
  if not value and hasattr(hub,'chat_controller'):hub.chat_controller.engine.interrupt()
  sync_microphone(hub)
 if key=='nube' and not value and hasattr(hub,'chat_controller'):
  engine=hub.chat_controller.engine
  if getattr(engine,'permission_cloud',False) or str(hub.route).startswith('cloud:'):engine.interrupt()
 for window in hub.windows:
  if 'routines' in window.pages:window.pages['routines'].refresh()

class RoutinePanel(QWidget):
 def __init__(self,screen):
  super().__init__();self.screen=screen;self.hub=screen.hub;layout=QVBoxLayout(self);layout.setContentsMargins(0,0,0,0)
  heading=QLabel('Rutinas y permisos');heading.setObjectName('title');layout.addWidget(heading)
  tabs=QTabWidget();layout.addWidget(tabs,1);self.tabs=tabs
  routines=QWidget();v=QVBoxLayout(routines);tabs.addTab(routines,'Rutinas');row=QHBoxLayout();v.addLayout(row);self.buttons={}
  for key,(title,note,_,_) in PRESETS.items():
   frame=QFrame();frame.setObjectName('card');column=QVBoxLayout(frame);label=QLabel(title);label.setObjectName('title');column.addWidget(label);desc=QLabel(note);desc.setWordWrap(True);column.addWidget(desc);button=QPushButton('Activar '+title);button.clicked.connect(lambda _,k=key:self.hub.routines.request(k));column.addWidget(button);row.addWidget(frame,1);self.buttons[key]=button
  self.status=QLabel();self.status.setWordWrap(True);v.addWidget(self.status)
  self.restore=QPushButton('↶ Restaurar estado anterior');self.restore.clicked.connect(lambda:self.hub.routines.request('restaurar'));v.addWidget(self.restore)
  info=QLabel('Las tres rutinas conservan tus aplicaciones, espacios y pantallas. Presentación evita el bloqueo y reposo automáticos; puedes bloquear manualmente. Desactívala al terminar.\n\nAhorro pausa el núcleo animado y reduce consultas de red, servicios y contenedores. El oído y los encargos siguen disponibles. No interrumpe los encargos: usa Memoria si necesitas detener trabajo pesado.\n\nSe guarda el estado previo a la primera rutina. Al restaurar se respetan los ajustes de brillo o energía que hayas cambiado después. El ahorro efectivo del perfil depende del controlador del equipo; el actual anuncia «placeholder».');info.setWordWrap(True);v.addWidget(info);v.addStretch()
  ram=QPushButton('Memoria y encargos…');ram.clicked.connect(screen.ram_menu);v.addWidget(ram)
  privacy=QWidget();pv=QVBoxLayout(privacy);tabs.addTab(privacy,'Permisos de Ágora')
  note=QLabel('Permitido no significa en uso. El último acceso muestra una comprobación real del permiso; no registra contenido. Estos controles afectan a Ágora y sus agentes, no a otras aplicaciones.');note.setWordWrap(True);pv.addWidget(note);self.checks={};self.usage={}
  explanations={'microfono':'Al desactivar se detienen el oído y la conversación de voz. Al activar vuelve «oye Ágora».','pantalla':'Capturas de visión y portal de ratón/teclado de Ágora. KDE mantiene sus propios permisos.','nube':'Impide nuevos envíos de conversaciones y planes a proveedores IA. La web y la consulta de cuota siguen siendo independientes.','encargos':'Impide iniciar nuevos pasos de agentes. No revierte acciones ya terminadas ni mata programas lanzados.','archivos':'Impide nuevos pasos de Código, Archivo y Lector, incluida la creación/prueba de proyectos.'}
  for key,title in permisos.NAMES.items():
   frame=QFrame();frame.setObjectName('card');r=QHBoxLayout(frame);left=QVBoxLayout();r.addLayout(left,1);check=QCheckBox(title);left.addWidget(check);desc=QLabel(explanations[key]);desc.setWordWrap(True);desc.setObjectName('muted');left.addWidget(desc);use=QLabel();use.setWordWrap(True);use.setMaximumWidth(310);r.addWidget(use);pv.addWidget(frame);self.checks[key]=check;self.usage[key]=use;check.toggled.connect(lambda value,k=key:self.change(k,value))
  self.runtime=QLabel();self.runtime.setWordWrap(True);pv.addWidget(self.runtime)
  warning=QLabel('Un paso o programa ya iniciado puede terminar. Para detener agentes y modelo en curso usa la parada de IA. Estos controles no son un aislamiento de scripts ejecutados.');warning.setWordWrap(True);pv.addWidget(warning)
  r=QHBoxLayout();pv.addLayout(r);stop=QPushButton('■ Parada de IA…');stop.clicked.connect(screen.emergency_stop);r.addWidget(stop);self.refresh()
 def change(self,key,value):
  try:permission_change(self.hub,key,value)
  except Exception as error:self.screen.toast('No se cambió el permiso',str(error)[:150]);self.refresh()
 def refresh(self):
  control=self.hub.routines
  for key,button in self.buttons.items():button.setEnabled(not control.busy);button.setText(('✓ ' if key==control.active else 'Activar ')+PRESETS[key][0])
  self.restore.setEnabled(bool(control.active) and not control.busy);self.status.setText(('Activa: '+PRESETS[control.active][0]+' · ' if control.active else '')+control.message)
  policy=permisos.policy();used=permisos.usage()
  for key,check in self.checks.items():
   check.blockSignals(True);check.setChecked(policy[key]);check.blockSignals(False);event=used.get(key,{})
   self.usage[key].setText(('Permitido' if policy[key] else 'Bloqueado')+('\nÚltimo acceso '+time.strftime('%H:%M:%S',time.localtime(event['at'])) if event.get('at') else '\nSin acceso registrado'))
  service=self.hub.state.get('services',{}).get('taller-oido','consultando')
  sample=self.hub.state.get('sample',{})
  self.runtime.setText('Oído: '+service+' · RAM disponible: '+(f"{sample['available']:.1f} GiB" if 'available' in sample else 'consultando'))
 def showEvent(self,event):self.refresh();super().showEvent(event)
