"""Espacios de aplicaciones nativas gestionados por KWin en el área de Ágora."""
import json,time,subprocess,re,os
from pathlib import Path
from PyQt6.QtCore import Qt,QPoint,QTimer
from PyQt6.QtGui import QRegion,QIcon
from PyQt6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QTabBar,QFrame,QMenu

def native_info():
 from bridge import run
 return run('''return workspace.windowList().filter(w=>w.normalWindow&&!w.dialog&&String(w.desktopFileName)!=='org.nimbo.Elegir'&&!(w.skipTaskbar&&w.skipPager&&w.skipSwitcher)&&!['nimbo-vista','nimbo-rotulo'].includes(String(w.caption))&&String(w.desktopFileName)!=='nimbo-centro'&&String(w.resourceClass)!=='kwin_wayland'&&String(w.resourceClass)!=='plasmashell').map(w=>({id:String(w.internalId),app:String(w.desktopFileName),klass:String(w.resourceClass),title:String(w.caption),rect:[w.frameGeometry.x,w.frameGeometry.y,w.frameGeometry.width,w.frameGeometry.height],border:w.noBorder,minimized:w.minimized,above:w.keepAbove,below:w.keepBelow,opacity:w.opacity,active:w.active,fullscreen:w.fullScreen,maximized:w.maximizeMode,least:w.minSize?[w.minSize.width,w.minSize.height]:[0,0],output:w.output?w.output.name:''}));''')
def native_snapshot():
 from bridge import run
 return run("""const all=workspace.windowList();return {ids:all.map(w=>String(w.internalId)),screens:workspace.screens.map(s=>s.name),lost:all.filter(w=>(w.normalWindow||w.dialog)&&w.minimized&&!(w.skipTaskbar&&w.skipPager&&w.skipSwitcher)&&!['nimbo-vista','nimbo-rotulo'].includes(String(w.caption))&&!['kwin_wayland','plasmashell'].includes(String(w.resourceClass))).map(w=>({id:String(w.internalId),app:String(w.desktopFileName),title:String(w.caption),output:w.output?w.output.name:''})),rows:all.filter(w=>w.normalWindow&&!w.dialog&&String(w.desktopFileName)!=='org.nimbo.Elegir'&&!(w.skipTaskbar&&w.skipPager&&w.skipSwitcher)&&!['nimbo-vista','nimbo-rotulo'].includes(String(w.caption))&&String(w.desktopFileName)!=='nimbo-centro'&&String(w.resourceClass)!=='kwin_wayland'&&String(w.resourceClass)!=='plasmashell').map(w=>({id:String(w.internalId),app:String(w.desktopFileName),klass:String(w.resourceClass),title:String(w.caption),rect:[w.frameGeometry.x,w.frameGeometry.y,w.frameGeometry.width,w.frameGeometry.height],border:w.noBorder,minimized:w.minimized,above:w.keepAbove,below:w.keepBelow,opacity:w.opacity,active:w.active,fullscreen:w.fullScreen,maximized:w.maximizeMode,least:w.minSize?[w.minSize.width,w.minSize.height]:[0,0],output:w.output?w.output.name:''}))};""")

from espacio_vista import Workspace

class Native:
 def __init__(self,hub):
  self.hub=hub;self.clients={};self.pending=[];self.current={};self.views={};self.geometry={};self.busy=False;self.dirty=False;self.ignored=set();self.last_applied=None;self.selection={};self.trees={};self.insets={};self.eye=None;self.eye_told=0;self.tiles={};self.focus_target=None;self.intent_until=0;self.moving={};self.growing=set();self.lost=[];self.placed=0
  self.file=Path(os.environ['XDG_RUNTIME_DIR'])/'nimbo-espacios.json'
  try:
   data=json.loads(self.file.read_text());self.clients=data.get('clients',{});self.current=data.get('current',{});self.ignored=set(data.get('ignored',[]));self.selection=data.get('selection',{});self.trees=data.get('trees',{});self.insets=data.get('insets',{});self.eye=data.get('eye')
  except Exception:pass
  self.clients={k:m for k,m in self.clients.items() if m.get('klass') not in ('kwin_wayland','plasmashell') and m.get('app')!='nimbo-centro'}
  from ventanas_estado import Presence
  self.presence=Presence();self.presence.settle(2);self.confirmed_closed=set();self.represent={};self.represent_serial=0
  self.known=set(self.clients);self.gap=2;self.next=0;self.asked=False
  self.titler=QTimer();self.titler.setSingleShot(True);self.titler.setInterval(1200);self.titler.timeout.connect(self.show_titles)
 # Cada pregunta a KWin carga un guion en su hilo principal. Con todo quieto se espacian hasta 15 s; los avisos de espacios.js despiertan al momento.
 def hurry(self):self.gap=2;self.next=0
 def due(self):
  from workspace import screens_off
  if 'native-refresh' in self.hub.jobs or time.monotonic()<self.next:return False
  if self.asked:                                    # la anterior no contestó: KWin va ahogado
   self.asked=False;self.gap=min(60,self.gap*2);self.next=time.monotonic()+self.gap;return False
  return not screens_off()
 def retitle(self,key,title):
  if key in self.clients and title and self.clients[key].get('title')!=title:
   self.clients[key]['title']=title
   if not self.titler.isActive():self.titler.start()
 def show_titles(self):
  self.save()
  for v in self.views.values():v.update_tabs()
 def save(self):
  self.insets={k:v for k,v in self.insets.items() if any(v) and set(k.split('+'))<=set(self.clients)}
  pending=self.file.with_suffix('.tmp');pending.write_text(json.dumps({'clients':self.clients,'current':self.current,'ignored':list(self.ignored),'selection':self.selection,'trees':self.trees,'insets':self.insets,'eye':self.eye}));pending.chmod(0o600);pending.replace(self.file)
 def topology(self,names):
  if not names:return
  selected={key for key,rect in self.geometry.values() if key};previous_selection=dict(self.selection)
  for key,m in self.clients.items():
   previous=m['screen'];preferred=m.setdefault('preferred',previous);m['screen']=preferred if preferred in names else names[0]
   if previous!=m['screen'] and previous_selection.get(previous+'|'+str(m['space']))==key:self.selection[m['screen']+'|'+str(m['space'])]=key
   if previous!=m['screen'] and key in selected:
    self.current[m['screen']]=m['space'];self.selection[m['screen']+'|'+str(m['space'])]=key
  self.save()
 def adopt(self,key,screen):
  if key in self.clients:self.hub.bridge.Select(key);return
  def found(rows):
   row=next((x for x in rows if x['id']==key),None)
   if not row:return
   self.ignored.discard(key);screen.page('workspace');self.hub.foreground=True;self.hub.place()
   self.pending.append({'names':{row['app'].lower(),row['klass'].lower()},'screen':screen.output_name,'space':self.current.get(screen.output_name,0),'until':time.monotonic()+3,'exclude':{x['id'] for x in rows if x['id']!=key}})
   self.event(row)
  self.hub.submit('native-adopt',native_info,callback=found)
 def launch_callback(self,screen,callback):
  screen.page('workspace');self.hub.foreground=True;self.hub.place()
  def ready(rows):
   self.pending.append({'names':set(),'screen':screen.output_name,'space':self.current.get(screen.output_name,0),'until':time.monotonic()+15,'exclude':{r['id'] for r in rows},'any':True})
   self.hub.submit('tray-activate',callback,callback=lambda _:None)
   QTimer.singleShot(800,self.scan_pending);QTimer.singleShot(2200,self.scan_pending)
  self.hub.submit('tray-snapshot',native_info,callback=ready)
 def view(self,screen):
  view=Workspace(screen,self);self.views[screen.output_name]=view;return view
 def launch(self,app,screen):
  import terminales_estancia,propios
  if terminales_estancia.intercept(self.hub,screen,app):return
  app=propios.ours(app)                                  # Dolphin y Konsole, por los de Ágora
  from centro_util import app_info
  info=app_info(app['id'])
  if info is None and not app.get('argv'):
   screen.toast('No se pudo abrir',app.get('name',app['id'])+' no tiene un lanzador válido.');return
  target_name=screen.output_name;target_space=self.current.get(target_name,0)
  klass=info.get_startup_wm_class() if info else ''
  names={app['id'].removesuffix('.desktop').lower(),(klass or '').lower()}
  if 'chrome' in app['id']:names|={'google-chrome','google-chrome-stable','com.google.chrome'}
  if info and info.get_executable():names.add(Path(info.get_executable()).name.lower())
  names.discard('')
  screen.page('workspace');self.hub.foreground=True;self.hub.place()
  def launch_with_snapshot(rows):
   if not app.get('argv'):
    existing=next((r for r in rows if {r.get('app','').lower(),r.get('klass','').lower()}&names),None)
    if existing:
     self.ignored.discard(existing['id'])
     if existing['id'] in self.clients:self.move(existing['id'],target_name,target_space)
     else:self.adopt(existing['id'],screen)
     return
   excluded={r['id'] for r in rows} if app.get('argv') else set()
   self.pending.append({'names':names,'screen':target_name,'space':target_space,'until':time.monotonic()+app.get('wait',35),'exclude':excluded,'any':app.get('any_new',False)})
   argv=app.get('argv') or ['gtk-launch',app['id']]
   log=Path(os.environ['XDG_RUNTIME_DIR'])/'nimbo-lanzador.log'
   with log.open('wb') as output:
    process=subprocess.Popen(['systemd-run','--user','--scope','--quiet','--collect',*argv],stdout=output,stderr=output)
   log.chmod(0o600)
   def check_launch():
    if process.poll() not in (None,0):
     text=log.read_text(errors='replace')[-600:];screen.toast('Error al abrir '+app.get('name',app['id']),text or 'El proceso terminó sin abrir una ventana.');print('Ágora: lanzador '+app['id']+' falló',flush=True)
   QTimer.singleShot(1000,check_launch)
   QTimer.singleShot(650,self.scan_pending);QTimer.singleShot(1700,self.scan_pending);QTimer.singleShot(4000,self.scan_pending)
  self.hub.submit('launch-'+str(time.monotonic()),native_info,callback=launch_with_snapshot)
 def scan_pending(self):
  if not self.pending:return
  def found(rows):
   for row in rows:self.event(row)
  self.hub.submit('native-scan',native_info,callback=found)
 def event(self,data):
  if self.paused() or not self.presence.ready():return
  if data.get('klass') in ('kwin_wayland','plasmashell') or data.get('app') in ('nimbo-centro','nimbo-sofa','org.nimbo.Elegir'):return
  key=data.get('id');now=time.monotonic();self.pending=[p for p in self.pending if p['until']>now]
  if key in self.ignored:return
  if key in self.clients:
   if data.get('title'):self.clients[key]['title']=data['title']
   return
  match=next((p for p in self.pending if key not in p.get('exclude',set()) and (p.get('any') or {data.get('app','').lower(),data.get('klass','').lower()}&p['names'])),None)
  if not match:
   if not data.get('fresh') or not self.hub.windows:return
   if data.get('app') in ('org.kde.plasmashell','kscreenlocker_greet','org.kde.spectacle'):return
   screen=next((w for w in self.hub.windows if w.output_name==data.get('output')),self.hub.windows[0])
   match={'screen':screen.output_name,'space':self.current.get(screen.output_name,0)}
   screen.page('workspace');self.hub.foreground=True;self.hub.place()
  else:self.pending.remove(match)
  grown=bool(data.get('maximized')) and not data.get('fullscreen')      # las que nacen maximizadas entran en su sitio, como todas
  self.clients[key]={**data,'screen':match['screen'],'preferred':match['screen'],'space':match['space'],'born':time.time(),'maxed':False};self.save()
  self.hub.bridge.Select(key)
  if hasattr(self.hub,'ayudantes'):self.hub.ayudantes.opened(key)
  if grown:self.maximize(key,False)
 def paused(self):return getattr(self.hub,'locked',False) or getattr(self.hub,'sleeping',False)
 def settle(self,seconds=3):
  self.presence.settle(seconds);self.confirmed_closed.clear();self.last_applied=None;self.focus_target=None
 def closed(self,key):
  # Removal signals during DPMS/resume can precede a complete compositor snapshot.
  # Reconcile against all live IDs after the grace period instead of erasing tabs now.
  if self.paused() or not self.presence.ready():return
  if key in self.clients:self.confirmed_closed.add(key)
  self.refresh()
 def recover_surfaces(self,screen=None):
  # Re-present only selected windows; no process restart, URL reload or focus change.
  if screen is not None and not any(key in self.clients for name,(key,_) in self.geometry.items() if name==screen):self.missing();return
  self.represent_serial+=1
  for output,tiles in self.tiles.items():
   for key in tiles:
    if (screen is None or screen==output) and key in self.clients:self.represent[key]=self.represent_serial
  self.last_applied=None;self.apply()
 @staticmethod
 def drift(row,meta,selected,rect,foreground):
  if not selected:return not row.get('minimized',False)
  fullscreen=row.get('fullscreen',False) or bool(row.get('maximized',0));maxed=row.get('maximized',0)==3 and not row.get('fullscreen',False)
  if row.get('minimized') or row.get('below',False):return True
  if row.get('output') and row['output']!=meta['screen']:return True
  if row.get('opacity',1)<.99:return True
  expected_above=bool(foreground and (maxed or not fullscreen))
  if 'above' in row and bool(row['above'])!=expected_above:return True
  if not fullscreen and 'border' in row and not row['border']:return True
  small=row.get('least') or (0,0)                  # un programa que no puede encoger más no se persigue
  return bool(not fullscreen and rect and not Native.fits(row['rect'],rect) and not Native.fits(row['rect'],[rect[0],rect[1],max(rect[2],small[0]),max(rect[3],small[1])]))
 def refresh(self):
  if self.paused() or not self.presence.ready():return
  generation=self.presence.generation;self.asked=True;asked=time.monotonic()
  def result(snapshot):
   self.asked=False
   if self.paused() or generation!=self.presence.generation or not self.presence.ready():return
   if not isinstance(snapshot,dict) or not isinstance(snapshot.get('rows'),list) or not isinstance(snapshot.get('ids'),list) or not snapshot.get('screens'):return
   rows=snapshot['rows'];live=set(snapshot['ids']);changed=False
   self.stray(snapshot.get('lost') or [])
   loose=any(row['id'] in self.ignored for row in rows)
   if loose!=self.loose:self.loose=loose;self.heads()
   if not rows and self.clients and not self.confirmed_closed:return
   gone=set(self.presence.absent(self.clients,live))|{key for key in self.confirmed_closed if key not in live}
   # Muñecos, bocadillos y paneles: existen para KWin, pero no son aplicaciones.
   apps={row['id'] for row in rows};gone|={key for key in self.clients if key in live and key not in apps}
   self.confirmed_closed.clear()
   for key in gone:
    m=self.clients.pop(key,None);changed=True
    if m and key not in live:
     try:(m.get('app') or '').startswith('org.freedesktop.impl.portal') or self.hub.recogida.broke(m,self.tiles.get(m.get('screen'),{}).get(key))
     except Exception as error:print('Ágora: cristales',type(error).__name__,str(error)[:120],flush=True)
    if m:print('Ágora: ventana ausente tras comprobaciones · '+(m.get('app') or 'sin nombre, de '+str(m.get('klass')))+' · espacio '+str(m.get('space',0)+1),flush=True)
   for row in rows:
    key=row['id']
    if key in self.clients:
     if self.clients[key]['title']!=row['title']:self.clients[key]['title']=row['title'];changed=True
     meta=self.clients[key];rect=self.tiles.get(meta['screen'],{}).get(key)
     small=[int(n) for n in row.get('least') or (0,0)]
     if small!=meta.get('least',[0,0]):meta['least']=small;changed=True
     if meta.get('fullscreen',False)!=row.get('fullscreen',False):meta['fullscreen']=row.get('fullscreen',False);self.last_applied=None;changed=True
     grown=row.get('maximized',0)==3 and not row.get('fullscreen',False)
     if bool(meta.get('maxed'))!=grown and key not in self.growing:             # con su propio botón, con Meta+RePág o arrastrándola
      meta['maxed']=grown;self.last_applied=None;changed=True
      if grown and rect is not None:self.selection[meta['screen']+'|'+str(meta['space'])]=key
     if self.moving.get(key,(0,))[0]>time.monotonic():continue          # la tienes en la mano
     if self.last_applied is not None and not self.busy and asked>self.placed:       # la foto es posterior a lo último que ordenó Ágora: esto lo has hecho tú
      if rect is not None and row.get('minimized'):QTimer.singleShot(0,lambda k=key:self.minimize(k));continue
      if meta.get('low') and not row.get('minimized'):QTimer.singleShot(0,lambda k=key:self.hub.bridge.Select(k));continue
     if self.drift(row,meta,rect is not None,rect,getattr(self.hub,'foreground',True)):self.last_applied=None;changed=True
    else:
     row['fresh']=key not in self.known
     self.event(row);changed=changed or key in self.clients
   self.known={row['id'] for row in rows}|set(self.clients)
   if changed:
    self.save()
    for v in self.views.values():v.update_tabs();self.fit(v)
   elif self.last_applied is None:self.apply()
   else:
    self.gap=2 if self.pending or self.missing_any() else min(15,self.gap*1.6)
    self.next=time.monotonic()+self.gap;return
   self.hurry()
  self.hub.submit('native-refresh',native_snapshot,callback=result)
 def missing_any(self):return bool(self.presence.missing)
 @staticmethod
 def fits(actual,target):
  return abs(actual[0]-target[0])<=2 and abs(actual[1]-target[1])<=2 and 0<=target[2]-actual[2]<=64 and 0<=target[3]-actual[3]<=64
 def fit(self,view):
  from PyQt6 import sip
  if sip.isdeleted(view) or sip.isdeleted(view.screen) or sip.isdeleted(view.screen.sc):return
  if view.screen.output_name not in [w.output_name for w in self.hub.windows]:return
  view.screen.snug()
  active=view.screen.stack.currentWidget() is view and not view.screen.city_mode
  frames=view.frames() if active else {};key=view.current_id() if frames else None
  for other in frames:                              # si pides otra ventana de las de al lado, la maximizada le deja sitio
   if other!=key and self.clients[other].get('maxed') and other not in self.growing:self.maximize(other,False)
  name=view.screen.output_name;tiles={}
  for k,(frame,hole) in frames.items():
   at=view.port.mapToGlobal(hole.topLeft());tiles[k]=[at.x(),at.y(),max(50,hole.width()),max(50,hole.height())]
  self.tiles[name]=tiles;self.geometry[name]=(key,tiles.get(key,[0,0,1,1]))
  if key:self.selection[view.slot()]=key;self.save()
  view.place_heads();view.screen.glass_sync();view.screen.cover_sync()
  self.eye_sync(view);self.hub.place();self.apply()
 def hide(self,screen):
  name=screen.output_name;self.tiles[name]={};screen.snug()
  if self.eye and self.eye['pantalla']==name:self.eye_tell(None)
  self.geometry[name]=(None,[0,0,1,1]);screen.cover_sync();self.hub.place();self.apply()
 def apply(self):
  if self.paused() or not self.presence.ready():return
  self.dirty=True;self.hurry()
  if self.busy:return
  self.busy=True;self.dirty=False
  metadata=[]
  for key,m in self.clients.items():
   rect=self.tiles.get(m['screen'],{}).get(key);metadata.append({'id':key,'active':rect is not None,'rect':rect or [0,0,1,1],'screen':m['screen'],'above':self.hub.foreground,'focus':self.focus_target==key,'represent':self.represent.get(key,0),'maxed':bool(rect is not None and m.get('maxed'))})
  code='''const rows=DATA;
const previous=workspace.activeWindow;let restoreActive=false;
for(const info of rows){const w=workspace.windowList().find(w=>String(w.internalId)===info.id);if(!w)continue;
 if(!info.active){w.keepAbove=false;w.minimized=true;continue;}
 const s=workspace.screens.find(s=>s.name===info.screen);if(s&&w.output!==s)workspace.sendClientToScreen(w,s);
 if(info.represent){if(w===previous)restoreActive=true;w.minimized=true;}
 w.opacity=1;w.keepBelow=false;w.desktops=workspace.desktops;
 if(w.fullScreen||(typeof w.maximizeMode==='number'&&w.maximizeMode!==0)){w.keepAbove=!w.fullScreen&&w.maximizeMode===3&&info.above;w.minimized=false;if(info.focus)workspace.activeWindow=w;if(info.maxed)workspace.raiseWindow(w);continue;}
 w.minimized=false;w.noBorder=true;w.keepAbove=info.above;
 w.frameGeometry={x:info.rect[0],y:info.rect[1],width:info.rect[2],height:info.rect[3]};if(info.focus)workspace.activeWindow=w;
}if(restoreActive&&previous&&!previous.minimized&&!rows.some(info=>info.focus))workspace.activeWindow=previous;
return [];'''.replace('DATA',json.dumps(metadata))
  signature=json.dumps(metadata,sort_keys=True)
  if signature==self.last_applied:self.busy=False;return
  focus=self.focus_target;generation=self.presence.generation;represented={row['id']:row['represent'] for row in metadata if row.get('represent')}
  from bridge import run
  def execute():
   if self.paused() or generation!=self.presence.generation:return None
   try:run(code);return True
   except Exception as error:print('Ágora: reintento de ventanas · '+type(error).__name__+' · '+str(error)[:200],flush=True);return False
  def done(ok):
   self.busy=False;self.placed=time.monotonic()
   if generation!=self.presence.generation or self.paused():self.last_applied=None;return
   if ok is None:self.last_applied=None;return
   if ok:
    self.last_applied=signature
    for key,serial in represented.items():
     if self.represent.get(key)==serial:self.represent.pop(key,None)
    if represented:self.last_applied=None
    if self.focus_target==focus:self.focus_target=None
   else:self.last_applied=None;QTimer.singleShot(400,self.apply);return
   if self.dirty:self.apply()
  self.hub.submit('native-place',execute,callback=done)
 def move(self,key,screen,space):
  if key not in self.clients or screen not in [w.output_name for w in self.hub.windows] or not 0<=space<4:return
  meta=self.clients[key];meta['screen']=screen;meta['preferred']=screen;meta['space']=space
  for view in self.views.values():view.update_tabs();self.fit(view)
  self.save();self.hub.bridge.Select(key)
 def moved(self,key,output):
  """KWin avisa de que una ventana ha cambiado de pantalla; output vacío: la acabas de coger."""
  if key not in self.clients:return
  self.moving[key]=(time.monotonic()+(1.5 if output else 30),output)
  if output:QTimer.singleShot(450,lambda:self.landed(key,output))
 def landed(self,key,output):
  if self.moving.get(key,(0,None))[1]!=output:return
  self.moving.pop(key,None);m=self.clients.get(key);names=[w.output_name for w in self.hub.windows]
  # Al enchufar o quitar una pantalla también se mueven, pero eso no lo has pedido tú: manda topology().
  if not m or self.paused() or not self.presence.ready() or output not in names or m['screen'] not in names:return
  if output==m['screen']:self.refresh();return
  self.move(key,output,self.current.get(output,0))
 def under(self,x,y):
  """La aplicación cuya cabecera, marco o pestaña está en ese punto."""
  from PyQt6 import sip
  for view in self.views.values():
   if sip.isdeleted(view) or not view.isVisible():continue
   index=view.tabs.tabAt(view.tabs.mapFromGlobal(QPoint(x,y))) if view.tabs.isVisible() else -1
   if index>=0:return view.tabs.tabData(index)
   at=view.port.mapFromGlobal(QPoint(x,y))
   for key,(frame,_hole) in view.frames().items():
    if frame.contains(at):return key
  return ''
 def grab(self,key,phase,x,y):
  """La has cogido por lo suyo (su cabecera o su borde): vale lo mismo que lo de vidrio. Devuelve su sitio, para que no se salga del marco."""
  if phase in ('roza','deja'):
   if self.pulling:return None                          # mientras tiras, sigue encendido el que llevas
   m=self.clients.get(key);view=self.views.get(m['screen']) if m and phase=='roza' else None
   for v in self.views.values():
    if v is not view:v.graze()
   if view is not None and not self.paused() and not m.get('maxed'):view.graze(key,x,y)
   return None
  m=self.clients.get(key);view=self.views.get(m['screen']) if m else None
  rect=self.tiles.get(m['screen'],{}).get(key) if m else None
  if view is None or self.paused() or m.get('maxed') or m.get('fullscreen'):return None
  if phase in ('coge','tira'):
   if rect is None:return None
   self.grabbed=(key,x,y);self.pulling=phase=='tira' and view.pull_take(key,x,y)       # por encima solo tiene la cabecera de vidrio: ahí, tirar es cogerla
  held=getattr(self,'grabbed',None)
  if not held or held[0]!=key:return rect
  if self.pulling:
   if phase=='lleva':view.pull(x,y)
   if phase=='suelta':self.pulling=False;view.pull_drop();self.grabbed=None;self.last_applied=None;self.apply()
   return view.place_of(key) or rect
  if view.held is None and phase=='lleva' and abs(x-held[1])+abs(y-held[2])>=24:view.lift(key)
  if view.held is not None:
   view.carry(key,view.port.mapFromGlobal(QPoint(x,y)))
   if phase=='suelta':view.drop(key)
  if phase=='suelta':self.grabbed=None;self.last_applied=None;self.apply()
  return self.tiles.get(m['screen'],{}).get(key) or rect
 def pinch(self,key,phase,x,y):
  """Un pellizco ante la cámara lleva la ventana como si la arrastraras por la cabecera."""
  if self.paused():return {}
  if phase=='coge':
   key=key or self.under(x,y);m=self.clients.get(key)
   if not m:return {}
   if key not in self.views[m['screen']].shown():self.hub.bridge.Select(key)
  m=self.clients.get(key);view=self.views.get(m['screen']) if m else None
  if view is None:return {}
  if phase=='coge' or view.held is None:view.lift(key)
  if phase!='coge':view.carry(key,view.port.mapFromGlobal(QPoint(x,y)))
  if phase=='suelta':view.drop(key)
  return {'key':key,'title':m.get('title') or m.get('app',''),'app':m.get('app','')}
 # La cámara de los gestos se funde con el borde de una ventana (acople.py): ella dice dónde la sueltas y Ágora contesta con su sitio y con el vidrio que la rodea.
 def eye_order(self,text):
  from PyQt6.QtDBus import QDBusConnection,QDBusMessage
  m=QDBusMessage.createMethodCall('org.nimbo.Ojo','/Ojo','org.nimbo.Ojo','Orden');m.setAutoStartService(False);m.setArguments([text])
  QDBusConnection.sessionBus().asyncCall(m,1500)
 def eye_tell(self,box):
  if box==self.eye_told:return
  self.eye_told=box;self.eye_order('sitio:'+json.dumps(box))
  if box:self.eye_soon()
 def eye_sync(self,view):
  if self.eye and self.eye.get('on') and self.eye['pantalla']==view.screen.output_name:self.eye_tell(view.eye_place())
 def eye_set(self,eye):
  self.eye=eye;self.save()
  self.eye_tell(self.eye_now())
 def eye_now(self):
  view=self.views.get(self.eye['pantalla']) if self.eye and self.eye.get('on') else None
  return view.eye_place() if view is not None and view.screen in self.hub.windows else None
 def eye_soon(self,wait=(60,520)):
  """El vidrio de alrededor, ya y cuando el marco deje de moverse."""
  if not hasattr(self,'eye_beat'):
   self.eye_beat=[QTimer() for _ in wait]
   for t in self.eye_beat:t.setSingleShot(True);t.timeout.connect(self.eye_glass)
  for t,ms in zip(self.eye_beat,wait):t.start(ms)
 def eye_glass(self):
  """Un trozo del vidrio que hay debajo de esa ventana: con él pinta la cámara su borde, y no se nota dónde empieza."""
  from PyQt6 import sip
  box=self.eye_told
  if not isinstance(box,dict):return
  view=self.views.get(self.eye['pantalla']) if self.eye else None
  if view is None or sip.isdeleted(view):return
  glass=view.screen.glass;x,y,w,h=box['caja'];top=glass.mapToGlobal(QPoint(0,0))
  from PyQt6.QtCore import QRect
  from PyQt6.QtGui import QImage
  r=QRect(x-44,y-44,w+88,h+88).translated(-top).intersected(glass.rect())
  if r.isEmpty():return
  image=glass.grabFramebuffer() if hasattr(glass,'grabFramebuffer') else glass.grab().toImage()
  glass.update();k=image.width()/max(1,glass.width())
  file=self.file.with_name('nimbo-ojo-vidrio.png');fresh=file.with_suffix('.nuevo')
  part=image.copy(QRect(round(r.x()*k),round(r.y()*k),round(r.width()*k),round(r.height()*k)))
  part.reinterpretAsFormat(QImage.Format.Format_RGBX8888 if 'RGBA8888' in part.format().name else QImage.Format.Format_RGB32)     # la gráfica no rellena la opacidad
  if part.save(str(fresh),'PNG',90):fresh.replace(file);self.eye_order('vidrio:'+json.dumps([r.x()+top.x(),r.y()+top.y(),r.width(),r.height()]))
 def eye_join(self,key,side):
  m=self.clients.get(key)
  if m and side in ('izquierda','derecha','arriba','abajo'):self.eye_set({'key':key,'pantalla':m['screen'],'lado':side,'a':.5,'talla':(self.eye or {}).get('talla') or [320,180],'on':True})
 def eye_loose(self):self.eye_set(None)
 def eye_ask(self,row):
  phase=row.get('fase')
  if self.paused():return None
  if phase=='adios':
   if self.eye:self.eye={**self.eye,'on':False};self.eye_told=None;self.save()
   return None
  if phase=='fuera':self.eye=None;self.eye_told=None;self.save();return None
  want=[max(60,min(1000,int(n))) for n in row['quiere']]
  if phase in ('hola','talla'):
   if self.eye:self.eye={**self.eye,'on':True,'talla':want}
  else:
   import acople
   box=[int(n) for n in row['caja']];found=None
   for view in self.views.values():
    w=view.screen
    if w not in self.hub.windows or w.stack.currentWidget() is not view or w.city_mode:continue
    if phase=='une':
     key=view.current_id()
     if key and view.frames() and w.geometry().contains(box[0]+box[2]//2,box[1]+box[3]//2) and row.get('lado') in acople.SIDES:found={'key':key,'pantalla':w.output_name,'lado':row['lado'],'a':.5,'talla':want,'on':True}
     continue
    off=view.port.mapToGlobal(QPoint(0,0))
    for key,(frame,hole) in view.frames().items():
     m=self.clients[key];maxed=m.get('maxed')
     if m.get('fullscreen'):continue
     r=w.geometry().getRect() if maxed else frame.translated(off).getRect();side=acople.side_of(r,box)
     if side:found={'key':key,'pantalla':w.output_name,'lado':side,'a':round(acople.along(r if maxed else hole.translated(off).getRect(),box,side),4),'talla':want,'on':True}
   self.eye=found
  self.save();self.eye_told=self.eye_now()
  if self.eye_told:self.eye_soon()
  return self.eye_told
 def eye_watch(self,on):
  """La cámara se apagó sin despedirse: se recuerda su sitio para la próxima. Encendida, su vidrio sigue al de la ventana si cambia de color."""
  if self.eye and self.eye.get('on'):
   if not on:self.eye={**self.eye,'on':False};self.eye_told=None;self.save()
   elif self.eye_told and self.hub.counter%(3 if any(w.glass.glow>.01 for w in self.hub.windows) else 15)==0:self.eye_glass()
 pulling=False
 loose=None                                               # si hay alguna fuera de Ágora; None: aún no se sabe
 def heads(self):
  """Los programas, sin sus botones de cerrar y compañía: ya los lleva la cabecera de vidrio (cabeceras.py). Con una ventana suelta vuelven, que ahí hacen falta."""
  import cabeceras
  self.hub.submit('native-heads',lambda loose=self.loose:cabeceras.follow(loose),callback=lambda _:None)
 def missing(self):
  for w in self.hub.windows:
   if w.isVisible():w.toast('Espacios','No hay ninguna aplicación abierta en este espacio. Ábrela con «＋».');return
 def fullscreen(self,key):
  if key not in self.clients:self.missing();return
  from bridge import run
  self.lift(key)
  code='const w=workspace.windowList().find(w=>String(w.internalId)==='+json.dumps(key)+');if(w){w.minimized=false;w.fullScreen=!w.fullScreen;w.keepAbove=!w.fullScreen;workspace.activeWindow=w;}return [];'
  self.last_applied=None
  self.hub.submit('native-fullscreen',lambda:run(code),callback=lambda _:QTimer.singleShot(150,self.refresh))
 def minimize(self,key):
  """A la barra. Se queda en su espacio, con su punto hueco, y vuelve a su mismo sitio al tocar su icono."""
  m=self.clients.get(key)
  if not m or m.get('low'):return
  m['low']=True;slot=m['screen']+'|'+str(m['space']);view=self.views.get(m['screen'])
  if self.selection.get(slot)==key:
   awake=[k for k,o in self.clients.items() if o['screen']==m['screen'] and o['space']==m['space'] and not o.get('low')]
   from mosaico import leaves
   beside=[k for k in leaves(self.trees.get(slot)) if k in awake] if view else []
   if awake:self.selection[slot]=self.focus_target=(beside or awake[::-1])[0];self.intent_until=time.monotonic()+1.2
  self.save()
  if view:view.update_tabs();self.fit(view)
  for w in self.hub.windows:w.fill_dock()
 def bare(self):
  """Windows + D: todas abajo; otra vez, las mismas arriba."""
  up=[k for k in getattr(self,'bared',[]) if self.clients.get(k,{}).get('low')]
  seen=[k for v in self.views.values() if v.screen in self.hub.windows for k in v.shown()]
  if seen:
   self.bared=seen
   for k in seen:self.minimize(k)
   for w in self.hub.windows:
    view=self.views.get(w.output_name)                 # las tapadas por otras tampoco se quedan en medio
    if view:
     for k in view.awake():self.bared.append(k);self.minimize(k)
   return
  for k in reversed(up):self.hub.bridge.Select(k)
  self.bared=[]
 def lift(self,key):
  """Ya no está minimizada."""
  if self.clients.get(key,{}).pop('low',None):
   self.save()
   for w in self.hub.windows:w.fill_dock()
 def stray(self,rows):
  """Minimizadas que Ágora no lleva (diálogos, ventanas sueltas): sin un icono en la barra se perderían."""
  rows=[r for r in rows if r['id'] not in self.clients]
  if rows!=self.lost:
   self.lost=rows
   for w in self.hub.windows:w.fill_dock()
 def bring(self,key):
  if key in self.clients:self.hub.bridge.Select(key);return
  from bridge import run
  self.hub.submit('native-bring',lambda:run('const w=workspace.windowList().find(w=>String(w.internalId)==='+json.dumps(key)+');if(w){w.minimized=false;workspace.raiseWindow(w);workspace.activeWindow=w;}return [];'),callback=lambda _:self.refresh())
 def maximize(self,key,on=None):
  """Toda la pantalla para ella, con el maximizado de KWin: así también lo sabe el programa y vale su propio botón."""
  if key not in self.clients:self.missing();return
  if key in self.growing:return
  m=self.clients[key];on=not m.get('maxed') if on is None else on;self.growing.add(key)
  if on:self.lift(key)
  if on:self.selection[m['screen']+'|'+str(m['space'])]=key
  from bridge import run
  code='const w=workspace.windowList().find(w=>String(w.internalId)==='+json.dumps(key)+');if(!w)return "";if(ON&&!w.maximizable)return "fija";if(ON&&w.fullScreen)w.fullScreen=false;w.setMaximize(ON,ON);if(ON){workspace.raiseWindow(w);workspace.activeWindow=w;}return "bien";'.replace('ON','true' if on else 'false')
  def work():
   try:return run(code)
   except Exception as error:print('Ágora: maximizar ·',str(error)[:160],flush=True);return ''
  def done(said):
   self.growing.discard(key);m=self.clients.get(key)
   if m is None:return
   if said=='bien':m['maxed']=on
   elif said=='fija':
    for w in self.hub.windows:
     if w.output_name==m['screen']:w.toast('Ventanas','Este programa no deja cambiar el tamaño de esa ventana.')
   self.last_applied=None;self.save();view=self.views.get(m['screen'])
   if view:view.update_tabs();self.fit(view)
  self.hub.submit('native-maximize-'+key,work,callback=done)
 def close(self,key):
  from bridge import run
  self.hub.submit('native-close-'+key,lambda:run('const w=workspace.windowList().find(w=>String(w.internalId)==='+json.dumps(key)+');if(w)w.closeWindow();return [];'),callback=lambda _:QTimer.singleShot(400,self.refresh))
 def detach(self,key):
  if key not in self.clients:self.missing();return
  self.ignored.add(key);m=self.clients.pop(key);self.save();rect=m.get('rect') or [30,30,900,650]
  from bridge import run
  code='const w=workspace.windowList().find(w=>String(w.internalId)==='+json.dumps(key)+');if(w){w.keepAbove=false;w.keepBelow=false;w.opacity=1;w.noBorder='+json.dumps(m.get('border',False))+';w.minimized=false;w.frameGeometry={x:'+str(rect[0])+',y:'+str(rect[1])+',width:'+str(rect[2])+',height:'+str(rect[3])+'};workspace.activeWindow=w;}return [];'
  for v in self.views.values():v.update_tabs();self.fit(v)
  self.hub.lower()
  self.hub.submit('native-detach',lambda:run(code),callback=lambda _:QTimer.singleShot(400,self.refresh))
