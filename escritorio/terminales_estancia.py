"""Terminales PTY nativas por estancia; no cambian a Espacios ni crean ventanas."""
import codecs,fcntl,os,pty,signal,struct,subprocess,sys,termios,uuid
from pathlib import Path
sys.path.insert(0,str(Path.home()/'.local/share/agora-term/vendor'))
import pyte
from PyQt6.QtCore import Qt,QEvent,QObject,QSocketNotifier,QTimer
from PyQt6.QtGui import QColor,QFontDatabase,QFontMetrics,QTextCursor,QTextCharFormat
from PyQt6.QtWidgets import QApplication,QFrame,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QTabWidget,QPlainTextEdit,QMessageBox
BASE=Path.home()/'.local/share/agora-term';CLI=Path.home()/'.local/bin/agora-legacy'
def room(screen):
 pane=screen.stack.currentWidget();key=next((k for k,v in screen.pages.items() if v is pane),'control')
 if key=='legacy':return 'legacy:'+ (pane.current() if hasattr(pane,'current') else 'panel')
 if key=='building':return 'edificio:'+str(getattr(pane,'key','especialista'))
 if key=='chat' and getattr(screen,'chat_view',None):return 'conversacion:'+str(screen.chat_view.s.conv['id'])
 return key
class ScreenBuffer(pyte.HistoryScreen):
 def write_process_input(self,data):
  if hasattr(self,'send'):self.send(data.encode())
class Terminal(QPlainTextEdit):
 def __init__(self,argv,cwd,manager):
  super().__init__();self.manager=manager;self.setObjectName('mono');self.setStyleSheet('QPlainTextEdit#mono{font-family:monospace;}');self.setReadOnly(True);self.setUndoRedoEnabled(False);self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap);self.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont));self.setMinimumSize(200,100);self.decoder=codecs.getincrementaldecoder('utf-8')('replace');self.buffer=ScreenBuffer(100,24,history=300);self.stream=pyte.Stream(self.buffer);self.buffer.send=self.send;self.master,slave=pty.openpty();self.closed=False
  env={**os.environ,'TERM':'xterm-256color','COLORTERM':'truecolor'};env.pop('COLUMNS',None);env.pop('LINES',None)
  self.process=subprocess.Popen([sys.executable,str(BASE/'pty_child.py'),'--',*argv],stdin=slave,stdout=slave,stderr=slave,pass_fds=(),cwd=cwd,env=env,start_new_session=True);os.close(slave);os.set_blocking(self.master,False);self.notifier=QSocketNotifier(self.master,QSocketNotifier.Type.Read,self);self.notifier.activated.connect(self.read);self.flush=QTimer(self);self.flush.setSingleShot(True);self.flush.setInterval(45);self.flush.timeout.connect(self.render)
 def send(self,data):
  if not self.closed:
   try:os.write(self.master,data)
   except (OSError,BlockingIOError):pass
 def read(self,*_):
  try:
   for _ in range(32):
    raw=os.read(self.master,16384)
    if not raw:self.eof();break
    self.stream.feed(self.decoder.decode(raw))
  except BlockingIOError:pass
  except OSError:self.eof()
  if not self.flush.isActive():self.flush.start()
 def eof(self):
  if self.closed:return
  self.notifier.setEnabled(False);self.closed=True;os.close(self.master);self.flush.start();QTimer.singleShot(100,self.manager.refresh)
 def resizeEvent(self,event):
  super().resizeEvent(event)
  if not hasattr(self,'master') or self.closed:return
  metrics=QFontMetrics(self.font());columns=max(20,self.viewport().width()//max(1,metrics.horizontalAdvance('M')));lines=max(4,self.viewport().height()//max(1,metrics.height()))
  self.buffer.resize(lines=lines,columns=columns)
  try:fcntl.ioctl(self.master,termios.TIOCSWINSZ,struct.pack('HHHH',lines,columns,0,0))
  except OSError:pass
  self.flush.start()
 def render(self):
  if not self.isVisible():return
  follow=self.verticalScrollBar().value()>=self.verticalScrollBar().maximum()-3;scroll=self.verticalScrollBar().value();rows=list(self.buffer.history.top)+[self.buffer.buffer[y] for y in range(self.buffer.lines)];default='#dfe9ea' if __import__('vitral').dark() else '#17394a';palette={'black':'#1c2028','red':'#ff5a5a','green':'#69bb94','brown':'#d0a76b','blue':'#72a5d2','magenta':'#ba91cb','cyan':'#72bdc9','white':'#d6dee6','default':default};cursor=QTextCursor(self.document());cursor.beginEditBlock();cursor.select(QTextCursor.SelectionType.Document);cursor.removeSelectedText();cursor.clearSelection()
  for y,line in enumerate(rows):
   color=None;run=''
   for x in range(self.buffer.columns):
    cell=line[x];fg=palette.get(cell.fg,'#'+cell.fg if len(cell.fg)==6 else default)
    if fg!=color and run:fmt=QTextCharFormat();fmt.setForeground(QColor(color));cursor.insertText(run,fmt);run=''
    color=fg;run+=cell.data
   if run:fmt=QTextCharFormat();fmt.setForeground(QColor(color));cursor.insertText(run,fmt)
   if y<len(rows)-1:cursor.insertText('\n')
  cursor.endEditBlock();position=(len(rows)-self.buffer.lines+self.buffer.cursor.y)*(self.buffer.columns+1)+self.buffer.cursor.x;cursor.setPosition(min(position,max(0,self.document().characterCount()-1)));self.setTextCursor(cursor)
  if follow:self.ensureCursorVisible()
  else:self.verticalScrollBar().setValue(scroll)
 def showEvent(self,event):super().showEvent(event);self.render()
 def keyPressEvent(self,event):
  key=event.key();mod=event.modifiers();ctrl=bool(mod&Qt.KeyboardModifier.ControlModifier);shift=bool(mod&Qt.KeyboardModifier.ShiftModifier)
  if ctrl and key==Qt.Key.Key_C and (shift or self.textCursor().hasSelection()):self.copy();return
  if ctrl and key==Qt.Key.Key_V:
   self.send(QApplication.clipboard().text().encode());return
  codes={Qt.Key.Key_Return:b'\r',Qt.Key.Key_Enter:b'\r',Qt.Key.Key_Backspace:b'\x7f',Qt.Key.Key_Tab:b'\t',Qt.Key.Key_Backtab:b'\x1b[Z',Qt.Key.Key_Escape:b'\x1b',Qt.Key.Key_Up:b'\x1b[A',Qt.Key.Key_Down:b'\x1b[B',Qt.Key.Key_Right:b'\x1b[C',Qt.Key.Key_Left:b'\x1b[D',Qt.Key.Key_Home:b'\x1b[H',Qt.Key.Key_End:b'\x1b[F',Qt.Key.Key_Delete:b'\x1b[3~',Qt.Key.Key_PageUp:b'\x1b[5~',Qt.Key.Key_PageDown:b'\x1b[6~'}
  if ctrl and Qt.Key.Key_A<=key<=Qt.Key.Key_Z:self.send(bytes([key-Qt.Key.Key_A+1]));return
  data=codes.get(key) or event.text().encode()
  if mod&Qt.KeyboardModifier.AltModifier:data=b'\x1b'+data
  self.send(data)
 def dispose(self):
  if self.process.poll() is None:
   try:os.killpg(self.process.pid,signal.SIGHUP)
   except ProcessLookupError:pass
  if not self.closed:self.notifier.setEnabled(False);os.close(self.master);self.closed=True
  self.hide();self.deleteLater()
class Dock(QFrame):
 def __init__(self,screen,manager):
  super().__init__(screen);self.screen=screen;self.manager=manager;self.setObjectName('opaco');v=QVBoxLayout(self);v.setContentsMargins(10,7,10,9);v.setSpacing(3);row=QHBoxLayout();self.title=QLabel();self.title.setObjectName('eyebrow');row.addWidget(self.title,1)
  for label,fn in [('+ Terminal',lambda:manager.new(screen)),('Asistente',lambda:__import__('asistente_estancia').open_here(screen)),('↕',self.expand),('Ocultar',self.hide_room)]:b=QPushButton(label);b.clicked.connect(fn);row.addWidget(b)
  self.tabs=QTabWidget();self.tabs.setTabsClosable(True);self.tabs.tabCloseRequested.connect(self.close_tab);v.addLayout(row);v.addWidget(self.tabs,1);self.height_hint=280;screen.installEventFilter(self);self.hide()
 def eventFilter(self,obj,event):
  if obj is self.screen and event.type()==QEvent.Type.Resize:self.place()
  return False
 def place(self):
  area=self.screen.stack.geometry();height=min(max(170,self.height_hint),max(170,area.height()-10));self.setGeometry(area.x(),area.y()+area.height()-height,area.width(),height)
  self.refit()
 def refit(self):
  native=getattr(self.screen.hub,'native',None)
  if native:
   view=native.views.get(self.screen.output_name)
   if view and self.screen.stack.currentWidget() is view:QTimer.singleShot(0,lambda:native.fit(view))
 def expand(self):self.height_hint=280 if self.height_hint>300 else self.screen.stack.height()-12;self.place()
 def hide_room(self):self.manager.hidden.add((self.screen.output_name,room(self.screen)));self.hide();self.refit()
 def close_tab(self,index):
  pane=self.tabs.widget(index);entry=next((r for r in self.manager.entries if r['pane'] is pane),None)
  if not entry:return
  if pane.process.poll() is None and QMessageBox.question(self.screen,'Cerrar terminal','¿Cerrar esta sesión y detener lo que está haciendo?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Cancel)!=QMessageBox.StandardButton.Yes:return
  self.tabs.removeTab(index);self.manager.entries.remove(entry);pane.dispose();self.manager.refresh()
class Manager(QObject):
 def __init__(self,hub):super().__init__(hub.app);self.hub=hub;self.entries=[];self.hidden=set();hub.app.aboutToQuit.connect(self.close_all)
 def effective(self,row):
  names=[w.output_name for w in self.hub.windows];return row['origin'] if row['origin'] in names else names[0] if names else row['origin']
 def new(self,screen,argv=None,title='Terminal'):
  key=room(screen);existing=[r for r in self.entries if r['room']==key and r.get('kind','terminal')=='terminal' and self.effective(r)==screen.output_name]
  if argv is None and existing and getattr(screen,'terminal_dock',None) and not screen.terminal_dock.isVisible():self.hidden.discard((screen.output_name,key));self.sync(screen);return
  argv=argv or ([str(CLI),'shell'] if key.startswith('legacy:') else [os.environ.get('SHELL','/usr/bin/zsh'),'-i']);cwd=str(Path.home())
  pane=screen.stack.currentWidget();view=getattr(pane,'view',None) or getattr(screen,'chat_view',None) if key.startswith(('edificio:','conversacion:')) else None
  if view:
   candidate=Path(view.s.conv.get('cwd',cwd))
   if candidate.is_dir():cwd=str(candidate)
  entry={'id':uuid.uuid4().hex[:8],'room':key,'origin':screen.output_name,'title':title,'pane':Terminal(argv,cwd,self)};entry['number']=1+max([e.get('number',0) for e in self.entries if e['room']==key]+[0]);self.entries.append(entry);self.hidden.discard((screen.output_name,key));self.sync(screen);dock=screen.terminal_dock;dock.tabs.setCurrentWidget(entry['pane']);entry['pane'].setFocus()
 def sync(self,screen):
  if not hasattr(screen,'stack') or not hasattr(screen,'pages'):return
  if not hasattr(screen,'terminal_dock'):screen.terminal_dock=Dock(screen,self)
  dock=screen.terminal_dock;key=room(screen);wanted=[r for r in self.entries if r['room']==key and self.effective(r)==screen.output_name]
  current=dock.tabs.currentWidget()
  for index in range(dock.tabs.count()-1,-1,-1):
   pane=dock.tabs.widget(index)
   if not any(r['pane'] is pane for r in wanted):dock.tabs.removeTab(index);pane.hide();pane.setParent(None)
  for r in wanted:
   if dock.tabs.indexOf(r['pane'])<0:dock.tabs.addTab(r['pane'],('Terminal' if r['title'].endswith('.desktop') else r['title'])+' '+str(r.get('number',1)))
  if current and dock.tabs.indexOf(current)>=0:dock.tabs.setCurrentWidget(current)
  label='CONVERSACIÓN' if key.startswith('conversacion:') else 'CENTRO' if key=='control' else key.replace(':',' / ').upper();dock.title.setText('TERMINALES · '+label);dock.place();dock.setVisible(bool(wanted) and (screen.output_name,key) not in self.hidden)
  if dock.isVisible():dock.raise_()
  dock.refit()
  import inline_dialogs
  for layer in inline_dialogs._layers:
   if layer.parentWidget() is screen:layer.raise_()
 def refresh(self):
  for screen in self.hub.windows:self.sync(screen)
 def close_all(self):
  for row in list(self.entries):row['pane'].dispose()
  self.entries=[]
def manager(hub):
 if not hasattr(hub,'terminals'):hub.terminals=Manager(hub)
 return hub.terminals
def sync(screen):manager(screen.hub).sync(screen)
def intercept(hub,screen,app):
 args=app.get('argv') or [];binary=Path(args[0]).name if args else '';appid=app.get('id','').lower()
 if binary not in ('konsole','xterm','xfce4-terminal') and appid not in ('org.kde.konsole.desktop','konsole.desktop','xterm.desktop'):return False
 command=args[args.index('-e')+1:] if '-e' in args else None
 if args and binary not in ('konsole','xterm','xfce4-terminal'):command=args
 manager(hub).new(screen,command,app.get('name') or 'Terminal');return True
def detach(hub):
 if hasattr(hub,'terminals'):
  for row in hub.terminals.entries:row['pane'].hide();row['pane'].setParent(None)
def restore(hub):
 if hasattr(hub,'terminals'):hub.terminals.refresh()

def remember(hub):
 if not hasattr(hub,'room_contexts'):hub.room_contexts={}
 for screen in hub.windows:
  pane=screen.stack.currentWidget();key=next((k for k,v in screen.pages.items() if v is pane),'control')
  context={'page':key}
  if key=='legacy' and hasattr(pane,'current'):context['tab']=pane.current()
  if key=='building':context.update(building=getattr(pane,'key',None),agent=getattr(pane,'agent',None))
  if context.get('tab') or context.get('building') or screen.output_name not in hub.room_contexts:hub.room_contexts[screen.output_name]=context
def restore_context(hub,screen,page,solo):
 context=getattr(hub,'room_contexts',{}).get(screen.output_name,{})
 if solo and not (context.get('tab') or context.get('building')):context=next((r for r in getattr(hub,'room_contexts',{}).values() if r.get('page')==page and (r.get('tab') or r.get('building'))),context)
 pane=screen.pages.get(page)
 if page=='legacy' and hasattr(pane,'tabs') and context.get('tab') in pane.tabs:pane.show(context['tab'])
 if page=='building' and context.get('building') and hasattr(pane,'enter'):pane.enter(context['building'],context.get('agent'))
