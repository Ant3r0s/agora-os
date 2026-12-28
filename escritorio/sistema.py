"""La bandeja de Plasma y los avisos que recibe la isla."""
import json,subprocess
from PyQt6.QtCore import QObject,pyqtSignal,pyqtSlot
from gi.repository import Gio,GLib

def call(service,path,interface,method,signature=None,values=()):
 c=Gio.bus_get_sync(Gio.BusType.SESSION)
 return c.call_sync(service,path,interface,method,GLib.Variant(signature,values) if signature else None,None,Gio.DBusCallFlags.NONE,1800,None).unpack()
def best_pixmap(rows):
 '''El dibujo que manda la propia aplicación: el más cercano a 32 px. [ancho, alto, ARGB en orden de red].'''
 good=[r for r in rows or [] if len(r)==3 and 0<r[0]<=512 and 0<r[1]<=512 and len(r[2])==r[0]*r[1]*4]
 if not good:return None
 w,h,data=min(good,key=lambda r:(r[0]<32,abs(r[0]-32)));return [w,h,bytes(data)]
def tray():
 try:
  paths=call('org.kde.StatusNotifierWatcher','/StatusNotifierWatcher','org.freedesktop.DBus.Properties','Get','(ss)',('org.kde.StatusNotifierWatcher','RegisteredStatusNotifierItems'))[0]
 except Exception:return []
 result=[]
 for full in paths:
  try:
   service,_,tail=full.partition('/');path='/'+tail if tail else '/StatusNotifierItem'
   d=call(service,path,'org.freedesktop.DBus.Properties','GetAll','(s)',('org.kde.StatusNotifierItem',))[0]
   if d.get('Status')=='Passive':continue
   result.append({'service':service,'path':path,'title':d.get('Title') or d.get('Id') or service,'icon':d.get('IconName') or '','folder':d.get('IconThemePath') or '','pixmap':best_pixmap(d.get('IconPixmap')),'attention':d.get('Status')=='NeedsAttention'})
  except Exception:continue
 return result
def desktop_state():
 def out(args):
  try:return subprocess.check_output(args,stderr=subprocess.DEVNULL,text=True,timeout=2).strip()
  except Exception:return ''
 return {'bluetooth':'encendido' if 'Powered: yes' in out(['bluetoothctl','show']) else 'apagado','volume':out(['wpctl','get-volume','@DEFAULT_AUDIO_SINK@'])}
class Notices(QObject):
 '''Los avisos que recibe la isla (isla.py). Aquí solo queda la lista del día, en memoria.'''
 changed=pyqtSignal();incoming=pyqtSignal(str,str);jobs=pyqtSignal(dict);FACE=('org.nimbo.Isla','/Isla','org.nimbo.Isla')
 def __init__(self):
  super().__init__();self.history=[];self.alive=False;self.error=''
  from PyQt6.QtDBus import QDBusConnection,QDBusServiceWatcher
  self.bus=QDBusConnection.sessionBus();self.bus.connect(*self.FACE,'Llega',self.added);self.bus.connect(*self.FACE,'Tareas',self.going)
  self.watcher=QDBusServiceWatcher(self.FACE[0],self.bus,QDBusServiceWatcher.WatchModeFlag.WatchForOwnerChange,self)
  self.watcher.serviceRegistered.connect(lambda _:self.meet());self.watcher.serviceUnregistered.connect(lambda _:(setattr(self,'alive',False),self.jobs.emit({})));self.meet()
 def message(self,method,*args):
  from PyQt6.QtDBus import QDBusMessage
  m=QDBusMessage.createMethodCall(*self.FACE,method);m.setAutoStartService(False);m.setArguments(list(args));return m
 def meet(self):
  '''Al empezar, o si la isla vuelve a arrancar: lo que ya haya recibido.'''
  self.alive=bool(self.bus.interface().isServiceRegistered(self.FACE[0]).value())
  if not self.alive:return
  got=self.bus.call(self.message('Historial'),timeout=900).arguments()
  try:rows=json.loads(got[0]) if got else []
  except (ValueError,TypeError):rows=[]
  if rows:self.history=rows;self.changed.emit()
  self.bus.callWithCallback(self.message('EnMarcha'),self.going,self.mute,2000)
 @pyqtSlot('QDBusError','QDBusMessage')
 def mute(self,_error,_message):pass
 @pyqtSlot(str)
 def going(self,data):
  '''Lo que está en marcha: {programa: {parte, cuenta}}, para los iconos de la barra.'''
  try:rows=json.loads(data)
  except ValueError:return
  self.jobs.emit({str(k):v for k,v in rows.items() if isinstance(v,dict)} if isinstance(rows,dict) else {})
 def send(self,method,*args):
  if self.alive:self.bus.send(self.message(method,*args))
  return self.alive
 def say(self,title,body):return self.send('Decir',title,body)
 def quiet(self,seconds):
  from PyQt6.QtDBus import QDBusArgument
  from PyQt6.QtCore import QMetaType
  return self.send('Silencio',QDBusArgument(max(0,int(seconds)),QMetaType.Type.UInt.value))
 @pyqtSlot(str)
 def added(self,data):
  try:row=json.loads(data)
  except ValueError:return
  self.history=[row]+[x for x in self.history if x['id']!=row['id']];self.history=self.history[:100]
  self.incoming.emit(str(row['title']),str(row['body']));self.changed.emit()
 def close(self,nid):
  from PyQt6.QtDBus import QDBusArgument
  from PyQt6.QtCore import QMetaType
  self.send('Cerrar',QDBusArgument(int(nid),QMetaType.Type.UInt.value))
  self.history=[x for x in self.history if x['id']!=nid];self.changed.emit()
 def clear(self):self.history.clear();self.send('Limpiar');self.changed.emit()
