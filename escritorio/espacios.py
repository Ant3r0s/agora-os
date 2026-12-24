"""Espacios de aplicaciones nativas gestionados por KWin en el área de Ágora."""
import json,time,subprocess,re,os
from pathlib import Path
from PyQt6.QtCore import Qt,QPoint,QTimer
from PyQt6.QtGui import QRegion,QIcon
from PyQt6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QTabBar,QFrame,QMenu

def native_info():
 from bridge import run
 return run('''return workspace.windowList().filter(w=>w.normalWindow&&!w.dialog&&!(w.skipTaskbar&&w.skipPager&&w.skipSwitcher)&&String(w.desktopFileName)!=='nimbo-centro'&&String(w.resourceClass)!=='kwin_wayland'&&String(w.resourceClass)!=='plasmashell').map(w=>({id:String(w.internalId),app:String(w.desktopFileName),klass:String(w.resourceClass),title:String(w.caption),rect:[w.frameGeometry.x,w.frameGeometry.y,w.frameGeometry.width,w.frameGeometry.height],border:w.noBorder,minimized:w.minimized,above:w.keepAbove,below:w.keepBelow,opacity:w.opacity,active:w.active,fullscreen:w.fullScreen,maximized:w.maximizeMode,output:w.output?w.output.name:''}));''')
def native_snapshot():
 from bridge import run
 return run("""const all=workspace.windowList();return {ids:all.map(w=>String(w.internalId)),screens:workspace.screens.map(s=>s.name),rows:all.filter(w=>w.normalWindow&&!w.dialog&&!(w.skipTaskbar&&w.skipPager&&w.skipSwitcher)&&String(w.desktopFileName)!=='nimbo-centro'&&String(w.resourceClass)!=='kwin_wayland'&&String(w.resourceClass)!=='plasmashell').map(w=>({id:String(w.internalId),app:String(w.desktopFileName),klass:String(w.resourceClass),title:String(w.caption),rect:[w.frameGeometry.x,w.frameGeometry.y,w.frameGeometry.width,w.frameGeometry.height],border:w.noBorder,minimized:w.minimized,above:w.keepAbove,below:w.keepBelow,opacity:w.opacity,active:w.active,fullscreen:w.fullScreen,maximized:w.maximizeMode,output:w.output?w.output.name:''}))};""")

class Workspace(QWidget):
 def __init__(self,screen,manager):
  super().__init__();self.screen=screen;self.m=manager;self.compact=screen.compact;self.space=manager.current.get(screen.output_name,0)
  v=QVBoxLayout(self);v.setContentsMargins(0,0,0,0);v.setSpacing(5 if self.compact else 9)
  r=QHBoxLayout();v.addLayout(r);title=QLabel('ESPACIOS' if self.compact else 'ESPACIOS DE APLICACIONES');title.setStyleSheet('color:#5585a5;font-weight:bold;');r.addWidget(title);r.addStretch()
  self.buttons=[]
  for i in range(4):
   b=QPushButton('Espacio '+str(i+1));b.setCheckable(True);b.clicked.connect(lambda _,k=i:self.change(k));r.addWidget(b);self.buttons.append(b)
  b=QPushButton('Vista global');b.clicked.connect(lambda:screen.page('overview'));r.addWidget(b)
  b=QPushButton('＋ Aplicación');b.clicked.connect(lambda:screen.page('apps'));r.addWidget(b)
  self.tabs=QTabBar();self.tabs.setExpanding(False);self.tabs.setMovable(False);self.tabs.setTabsClosable(True);self.tabs.setUsesScrollButtons(True);self.tabs.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu);self.tabs.customContextMenuRequested.connect(self.tab_menu);self.tabs.currentChanged.connect(self.selected);self.tabs.tabCloseRequested.connect(self.close_client);
  if self.compact:
   for i in range(r.count()-1,-1,-1):
    if r.itemAt(i).spacerItem():r.takeAt(i)
   r.insertWidget(1,self.tabs,1)
   self.tabs.setMaximumHeight(27)
   for b in self.buttons:b.setStyleSheet('font-size:10px;padding:3px 5px;')
  else:v.addWidget(self.tabs)
  self.port=QFrame();self.port.setObjectName('card');v.addWidget(self.port,1)
  pv=QVBoxLayout(self.port);pv.addStretch();label=QLabel('Tu espacio de trabajo');label.setStyleSheet('font-size:25px;font-weight:bold;color:#477ba2');label.setAlignment(Qt.AlignmentFlag.AlignCenter);pv.addWidget(label)
  label=QLabel('Abre una aplicación desde Ágora. Sus ventanas aparecerán aquí.\nPuedes mantener varias y cambiar entre pestañas y espacios.');label.setAlignment(Qt.AlignmentFlag.AlignCenter);label.setStyleSheet('color:#6c8597');pv.addWidget(label);pv.addStretch()
  if self.compact:
   more=QPushButton('⋯');menu=QMenu(more);more.setMenu(menu);r.addWidget(more)
   menu.addAction('Pantalla completa / volver',lambda:self.m.fullscreen(self.current_id()))
   menu.addAction('Sacar de Ágora',lambda:self.m.detach(self.current_id()))
   menu.addAction('Actualizar ventanas',self.m.refresh)
   menu.addAction('Recuperar vista sin cerrar',lambda:self.m.recover_surfaces(self.screen.output_name))
  else:
   row=QHBoxLayout();v.addLayout(row)
   self.note=QLabel('Aplicaciones nativas · área gestionada por Ágora');self.note.setStyleSheet('color:#6c8597');row.addWidget(self.note,1)
   b=QPushButton('⛶ Pantalla completa');b.clicked.connect(lambda:self.m.fullscreen(self.current_id()));row.addWidget(b)
   b=QPushButton('Sacar de Ágora');b.clicked.connect(lambda:self.m.detach(self.current_id()));row.addWidget(b)
   b=QPushButton('Recuperar vista');b.setToolTip('Vuelve a mostrar la aplicación sin cerrarla ni recargar sus pestañas');b.clicked.connect(lambda:self.m.recover_surfaces(self.screen.output_name));row.addWidget(b)
  self.update_tabs()
 def ids(self):return [key for key,meta in self.m.clients.items() if meta['screen']==self.screen.output_name and meta['space']==self.space]
 def current_id(self):return self.tabs.tabData(self.tabs.currentIndex()) if self.tabs.currentIndex()>=0 else None
 def update_tabs(self):
  current=self.m.selection.get(self.screen.output_name+'|'+str(self.space),self.current_id());self.tabs.blockSignals(True)
  while self.tabs.count():self.tabs.removeTab(0)
  for key in self.ids():
   meta=self.m.clients[key];idx=self.tabs.addTab(meta['title'][:45] or meta.get('app','Aplicación'));self.tabs.setTabData(idx,key)
   self.tabs.setTabToolTip(idx,meta['title'])
   icon=Path(__file__).parent/'assets/app-icons'/(meta.get('app','')+'.desktop.png')
   if icon.is_file():self.tabs.setTabIcon(idx,QIcon(str(icon)))
   if key==current:self.tabs.setCurrentIndex(idx)
  for i,b in enumerate(self.buttons):
   b.setChecked(i==self.space);count=sum(1 for m in self.m.clients.values() if m['screen']==self.screen.output_name and m['space']==i);b.setText('Espacio '+str(i+1)+((' · '+str(count)) if count else ''))
  self.tabs.blockSignals(False)
 def change(self,space):
  if self.current_id():self.m.selection[self.screen.output_name+'|'+str(self.space)]=self.current_id()
  self.space=space;self.m.current[self.screen.output_name]=space;self.m.save();self.update_tabs();self.m.focus_target=self.current_id();self.m.intent_until=time.monotonic()+1.2;self.m.fit(self)
 def selected(self,*_):
  if self.current_id():self.m.selection[self.screen.output_name+'|'+str(self.space)]=self.current_id()
  self.m.save();self.m.focus_target=self.current_id();self.m.intent_until=time.monotonic()+1.2;self.m.fit(self)
 def tab_menu(self,pos):
  index=self.tabs.tabAt(pos)
  if index<0:return
  key=self.tabs.tabData(index);menu=QMenu(self)
  menu.addAction('Pantalla completa / volver',lambda:self.m.fullscreen(key))
  move=menu.addMenu('Mover a espacio')
  for i in range(4):move.addAction('Espacio '+str(i+1),lambda _,n=i:self.m.move(key,self.screen.output_name,n))
  monitors=menu.addMenu('Mover a pantalla')
  for window in self.m.hub.windows:monitors.addAction(window.output_name,lambda _,name=window.output_name:self.m.move(key,name,self.space))
  menu.addSeparator();menu.addAction('Sacar de Ágora',lambda:self.m.detach(key));menu.addAction('Cerrar ventana',lambda:self.m.close(key));menu.exec(self.tabs.mapToGlobal(pos))
 def close_client(self,index):
  key=self.tabs.tabData(index)
  if key:self.m.close(key)
 def resizeEvent(self,e):
  super().resizeEvent(e);QTimer.singleShot(70,lambda:self.m.fit(self))
class Native:
 def __init__(self,hub):
  self.hub=hub;self.clients={};self.pending=[];self.current={};self.views={};self.geometry={};self.busy=False;self.dirty=False;self.ignored=set();self.last_applied=None;self.selection={};self.focus_target=None;self.intent_until=0
  self.file=Path(os.environ['XDG_RUNTIME_DIR'])/'nimbo-espacios.json'
  try:
   data=json.loads(self.file.read_text());self.clients=data.get('clients',{});self.current=data.get('current',{});self.ignored=set(data.get('ignored',[]));self.selection=data.get('selection',{})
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
  pending=self.file.with_suffix('.tmp');pending.write_text(json.dumps({'clients':self.clients,'current':self.current,'ignored':list(self.ignored),'selection':self.selection}));pending.chmod(0o600);pending.replace(self.file)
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
  import terminales_estancia
  if terminales_estancia.intercept(self.hub,screen,app):return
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
  if data.get('klass') in ('kwin_wayland','plasmashell') or data.get('app') in ('nimbo-centro','nimbo-sofa'):return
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
  self.clients[key]={**data,'screen':match['screen'],'preferred':match['screen'],'space':match['space']};self.save()
  self.hub.bridge.Select(key)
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
  for output,(key,rect) in self.geometry.items():
   if (screen is None or screen==output) and key in self.clients:self.represent[key]=self.represent_serial
  self.last_applied=None;self.apply()
 @staticmethod
 def drift(row,meta,selected,rect,foreground):
  if not selected:return not row.get('minimized',False)
  fullscreen=row.get('fullscreen',False) or bool(row.get('maximized',0))
  if row.get('minimized') or row.get('below',False):return True
  if row.get('output') and row['output']!=meta['screen']:return True
  if row.get('opacity',1)<.99:return True
  expected_above=bool(foreground and not fullscreen)
  if 'above' in row and bool(row['above'])!=expected_above:return True
  if not fullscreen and 'border' in row and not row['border']:return True
  return bool(not fullscreen and rect and not Native.fits(row['rect'],rect))
 def refresh(self):
  if self.paused() or not self.presence.ready():return
  generation=self.presence.generation;self.asked=True
  def result(snapshot):
   self.asked=False
   if self.paused() or generation!=self.presence.generation or not self.presence.ready():return
   if not isinstance(snapshot,dict) or not isinstance(snapshot.get('rows'),list) or not isinstance(snapshot.get('ids'),list) or not snapshot.get('screens'):return
   rows=snapshot['rows'];live=set(snapshot['ids']);changed=False
   if not rows and self.clients and not self.confirmed_closed:return
   gone=set(self.presence.absent(self.clients,live))|{key for key in self.confirmed_closed if key not in live}
   # Muñecos, bocadillos y paneles: existen para KWin, pero no son aplicaciones.
   apps={row['id'] for row in rows};gone|={key for key in self.clients if key in live and key not in apps}
   self.confirmed_closed.clear()
   for key in gone:
    m=self.clients.pop(key,None);changed=True
    if m:print('Ágora: ventana ausente tras comprobaciones · '+m.get('app','')+' · espacio '+str(m.get('space',0)+1),flush=True)
   for row in rows:
    key=row['id']
    if key in self.clients:
     if self.clients[key]['title']!=row['title']:self.clients[key]['title']=row['title'];changed=True
     meta=self.clients[key];selected,rect=self.geometry.get(meta['screen'],(None,None))
     if meta.get('fullscreen',False)!=row.get('fullscreen',False):meta['fullscreen']=row.get('fullscreen',False);self.last_applied=None;changed=True
     if self.drift(row,meta,selected==key,rect,getattr(self.hub,'foreground',True)):self.last_applied=None;changed=True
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
  active=view.screen.stack.currentWidget() is view
  key=view.current_id() if active else None
  area=view.port.mapToGlobal(QPoint(2,2));rect=[area.x(),area.y(),max(50,view.port.width()-4),max(50,view.port.height()-4)]
  dock=getattr(view.screen,'terminal_dock',None)
  if dock and dock.isVisible():rect[3]=min(rect[3],max(50,dock.mapToGlobal(QPoint(0,0)).y()-area.y()-5))
  name=view.screen.output_name;self.geometry[name]=(key,rect)
  if key:self.selection[name+'|'+str(view.space)]=key;self.save()
  region=QRegion(view.screen.rect())
  if key:
   local=view.port.mapTo(view.screen,QPoint(2,2));region=region.subtracted(QRegion(local.x(),local.y(),rect[2],rect[3]))
  view.port.setStyleSheet('QFrame#card{background:transparent;border:1px solid #bfd6e5;}' if key else '')
  for label in view.port.findChildren(QLabel):label.setVisible(not bool(key))
  view.screen.clearMask();view.screen.update()
  self.hub.place();self.apply()
 def hide(self,screen):
  screen.clearMask();screen.update();name=screen.output_name
  self.geometry[name]=(None,[0,0,1,1]);self.hub.place();self.apply()
 def apply(self):
  if self.paused() or not self.presence.ready():return
  self.dirty=True;self.hurry()
  if self.busy:return
  self.busy=True;self.dirty=False
  metadata=[]
  for key,m in self.clients.items():
   selected,rect=self.geometry.get(m['screen'],(None,[0,0,1,1]));metadata.append({'id':key,'active':selected==key,'rect':rect,'screen':m['screen'],'above':self.hub.foreground,'focus':self.focus_target==key,'represent':self.represent.get(key,0)})
  code='''const rows=DATA;
const previous=workspace.activeWindow;let restoreActive=false;
for(const info of rows){const w=workspace.windowList().find(w=>String(w.internalId)===info.id);if(!w)continue;
 if(!info.active){w.keepAbove=false;w.minimized=true;continue;}
 const s=workspace.screens.find(s=>s.name===info.screen);if(s&&w.output!==s)workspace.sendClientToScreen(w,s);
 if(info.represent){if(w===previous)restoreActive=true;w.minimized=true;}
 w.opacity=1;w.keepBelow=false;w.desktops=workspace.desktops;
 if(w.fullScreen||(typeof w.maximizeMode==='number'&&w.maximizeMode!==0)){w.keepAbove=false;w.minimized=false;if(info.focus)workspace.activeWindow=w;continue;}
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
   self.busy=False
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
 def missing(self):
  for w in self.hub.windows:
   if w.isVisible():w.toast('Espacios','No hay ninguna aplicación abierta en este espacio. Ábrela con «＋ Aplicación».');return
 def fullscreen(self,key):
  if key not in self.clients:self.missing();return
  from bridge import run
  code='const w=workspace.windowList().find(w=>String(w.internalId)==='+json.dumps(key)+');if(w){w.fullScreen=!w.fullScreen;w.keepAbove=!w.fullScreen;workspace.activeWindow=w;}return [];'
  self.last_applied=None
  self.hub.submit('native-fullscreen',lambda:run(code),callback=lambda _:QTimer.singleShot(150,self.refresh))
 def close(self,key):
  from bridge import run
  self.hub.submit('native-close',lambda:run('const w=workspace.windowList().find(w=>String(w.internalId)==='+json.dumps(key)+');if(w)w.closeWindow();return [];'),callback=lambda _:QTimer.singleShot(400,self.refresh))
 def detach(self,key):
  if key not in self.clients:self.missing();return
  self.ignored.add(key);m=self.clients.pop(key);self.save();rect=m.get('rect') or [30,30,900,650]
  from bridge import run
  code='const w=workspace.windowList().find(w=>String(w.internalId)==='+json.dumps(key)+');if(w){w.keepAbove=false;w.keepBelow=false;w.opacity=1;w.noBorder='+json.dumps(m.get('border',False))+';w.minimized=false;w.frameGeometry={x:'+str(rect[0])+',y:'+str(rect[1])+',width:'+str(rect[2])+',height:'+str(rect[3])+'};workspace.activeWindow=w;}return [];'
  for v in self.views.values():v.update_tabs();self.fit(v)
  self.hub.lower()
  self.hub.submit('native-detach',lambda:run(code),callback=lambda _:QTimer.singleShot(400,self.refresh))
