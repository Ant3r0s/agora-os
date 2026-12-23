"""Bandeja y notificaciones reales de Plasma, sin sustituir sus servidores."""
import time,subprocess
from PyQt6.QtCore import QObject,pyqtSignal,QUrl,QTimer,QMetaObject,Q_ARG
from PyQt6.QtQml import QQmlEngine,QQmlComponent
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
 changed=pyqtSignal();incoming=pyqtSignal(str,str)
 def __init__(self):
  super().__init__();self.history=[];self.engine=QQmlEngine();self.component=QQmlComponent(self.engine)
  self.component.setData(b'import QtQml\nimport org.kde.notificationmanager as N\nQtObject { property var notices: N.WatchedNotificationsModel {} }',QUrl())
  self.root=self.component.create();self.model=self.root.property('notices') if self.root else None
  self.error='; '.join(x.toString() for x in self.component.errors())
  if self.model:
   self.model.rowsInserted.connect(self.added);self.model.dataChanged.connect(lambda *_:self.changed.emit())
 def added(self,parent,first,last):
  roles={bytes(v).decode():k for k,v in self.model.roleNames().items()}
  for i in range(first,last+1):
   idx=self.model.index(i,0)
   def get(name):return self.model.data(idx,roles[name]) if name in roles else ''
   row={'id':get('notificationId'),'app':get('applicationName'),'title':get('summary'),'body':get('body'),'at':time.strftime('%H:%M'),'active':True}
   self.history=[x for x in self.history if x['id']!=row['id']];self.history.insert(0,row);self.history=self.history[:100]
   self.incoming.emit(str(row['title']),str(row['body']))
  self.changed.emit()
 def close(self,nid):
  if self.model:QMetaObject.invokeMethod(self.model,'close',Q_ARG('uint',int(nid)))
  self.history=[x for x in self.history if x['id']!=nid];self.changed.emit()
 def clear(self):self.history.clear();self.changed.emit()
