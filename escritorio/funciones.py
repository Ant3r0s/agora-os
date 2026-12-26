"""Herramientas ligeras del centro: búsqueda, mapa de espacios y multimedia."""
import ast,operator,math,json,subprocess,unicodedata
from pathlib import Path
from PyQt6.QtCore import Qt,QSize
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QGridLayout,QLabel,QLineEdit,QListWidget,QListWidgetItem,QPushButton,QScrollArea,QFrame,QApplication
HERE=Path(__file__).parent

def normalized(text):return ''.join(c for c in unicodedata.normalize('NFKD',text.casefold()) if not unicodedata.combining(c))
def calculate(expression):
 if len(expression)>160:raise ValueError('Expresión demasiado larga')
 tree=ast.parse(expression,mode='eval');ops={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,ast.FloorDiv:operator.floordiv,ast.Mod:operator.mod,ast.Pow:operator.pow,ast.USub:operator.neg,ast.UAdd:operator.pos}
 def visit(node):
  if isinstance(node,ast.Constant) and type(node.value) in (int,float):result=node.value
  elif isinstance(node,ast.BinOp) and type(node.op) in ops:
   a,b=visit(node.left),visit(node.right)
   if isinstance(node.op,ast.Pow) and abs(b)>12:raise ValueError('Exponente máximo 12')
   result=ops[type(node.op)](a,b)
  elif isinstance(node,ast.UnaryOp) and type(node.op) in ops:result=ops[type(node.op)](visit(node.operand))
  else:raise ValueError('Usa números, paréntesis y operaciones aritméticas')
  if abs(result)>1e100 or isinstance(result,complex):raise ValueError('Resultado fuera de rango')
  return result
 return str(visit(tree.body))
def button(text,fn):
 w=QPushButton(text);w.clicked.connect(fn);return w
class Palette(QWidget):
 def __init__(self,screen):
  super().__init__();self.screen=screen;self.hub=screen.hub;v=QVBoxLayout(self);v.setContentsMargins(0,0,0,0)
  title=QLabel('BUSCAR Y HACER  /  Meta + K');title.setStyleSheet('font-size:20px;font-weight:bold;color:#377ba9');v.addWidget(title)
  self.query=QLineEdit();self.query.setPlaceholderText('Busca apps, ventanas, proyectos o acciones · = (125 + 50) * 1.21');v.addWidget(self.query)
  self.results=QListWidget();self.results.setIconSize(QSize(30,30));v.addWidget(self.results,1)
  tip=QLabel('Escribe y pulsa Intro. El cálculo se copia al portapapeles. No se ejecutan órdenes de terminal desde esta búsqueda.');tip.setWordWrap(True);tip.setStyleSheet('color:#6e8498');v.addWidget(tip)
  self.query.textChanged.connect(self.fill);self.query.returnPressed.connect(self.activate);self.results.itemActivated.connect(lambda *_:self.activate())
  data=json.loads(subprocess.check_output(['/usr/bin/python',str(Path.home()/'.local/share/taller/catalog.py')],timeout=5));self.apps=data;self.actions={};self.fill()
 def add(self,text,fn,icon=None):
  item=QListWidgetItem(text);key=str(len(self.actions));self.actions[key]=fn;item.setData(Qt.ItemDataRole.UserRole,key)
  if icon:item.setIcon(QIcon(str(icon)))
  self.results.addItem(item)
 def fill(self,text=''):
  self.results.clear();self.actions={};query=normalized(text.strip())
  if query.startswith('='):
   try:
    result=calculate(text.strip()[1:].strip());self.add('= '+result+'  ·  Intro para copiar',lambda:QApplication.clipboard().setText(result))
   except Exception as e:self.add(str(e),lambda:None)
   return
  def matches(name):return all(word in normalized(name) for word in query.split())
  for key,meta in self.hub.native.clients.items():
   name=meta['title']+'  ·  Espacio '+str(meta['space']+1)+' · '+meta['screen']
   if matches(name):self.add('VENTANA  '+name,lambda k=key:self.hub.bridge.Select(k),HERE/'assets/app-icons'/(meta['app']+'.desktop.png'))
  commands=[('Rutinas Trabajo Presentación Ahorro y permisos de Ágora','routines'),('Encargos avanzados Hermes Codex Telegram','advanced'),('Centro de mando','control'),('Vista global de los espacios','overview'),('Conversación con Ágora','chat'),('Agentes y actividad','agents'),('Guía y atajos','guide'),('Cuentas y conexiones','settings'),('Control del PC y todos los ajustes','system'),('Multimedia y reproducción','media'),('Notificaciones','notifications')]
  for name,page in commands:
   if matches(name):self.add('ACCIÓN  '+name,lambda p=page:self.screen.page(p))
  for name,fn in (('La lupa: rodea algo y se convierte en lo que es',lambda:self.hub.canvas('lupa')),('Clavar un trozo de pantalla encima de todo',lambda:self.hub.canvas('clavar')),('Dibujar en la pantalla: lápiz, flecha, marco y foco',lambda:self.hub.canvas('dibujar')),('Cuentagotas: coger un color de la pantalla',lambda:self.hub.pick_color()),('Archivos: tus carpetas, y cómo estaban otros días',lambda:self.screen.command_app(['dolphin'],'org.nimbo.Archivos')),('Navegador vitral',lambda:self.screen.open_pin('org.nimbo.Navegador')),('Recuperar la última ventana cerrada',lambda:self.hub.recogida.back() or self.screen.toast('Cristales','No hay ninguna ventana que recuperar.')),('Tu día en la ciudad: el salvapantallas, ahora',lambda:self.hub.day_film()),('Salvapantallas de tu día: encender o apagar',lambda:self.hub.day_film(True)),('Móvil en ventana: verlo y manejarlo aquí',lambda:self.screen.open_compa('telefono')),('Mesas: guardar y montar proyectos enteros',lambda:self.screen.open_compa('mesas')),('Recuerdos: buscar en todo lo que has visto',lambda:self.screen.open_compa('recuerdos')),('Terminal en su ventana',lambda:self.screen.command_app(['konsole'],'org.nimbo.Terminal')),('La gota: qué hacer con el texto elegido',lambda:__import__('datos').command(['gdbus','call','--session','--dest','org.nimbo.Gota','--object-path','/Gota','--method','org.nimbo.Gota.Mostrar'])),
                  ('Copiar texto de la pantalla',self.hub.copy_text),('Tu internet: qué lo está usando',lambda:self.screen.open_compa('red')),('Quién habla con quién en la ciudad',lambda:self.screen.open_compa('lazos'))):
   if matches(name):self.add('ACCIÓN  '+name,fn)
  from control_pc import catalog,matches as setting_matches,launch as setting_launch
  if query:
   for entry in catalog():
    if setting_matches(entry,query):self.add('AJUSTE  '+entry['name'],lambda e=entry:setting_launch(self.screen,e))
  for n in range(4):
   if matches('Espacio '+str(n+1)):self.add('IR A ESPACIO '+str(n+1),lambda i=n:self.go(i))
  for app in self.apps:
   if matches(app['name']+' '+app.get('description','')):self.add('APP  '+app['name'],lambda a=app:self.hub.native.launch(a,self.screen),HERE/'assets/app-icons'/(app['id']+'.png'))
  import nimbo_mesas,mesas_vista
  for m in nimbo_mesas.load():
   if matches('mesa '+m['nombre']):self.add('MESA  '+m['nombre'],lambda i=m['id']:mesas_vista.mount(self.hub,i,lambda t:self.screen.toast('Mesas',t)))
  if len(query)>1:
   def remember(t=text.strip()):
    sheet=self.screen.open_compa('recuerdos');sheet.input.setText(t);sheet.look()
   self.add('BUSCAR EN TUS RECUERDOS  '+text.strip(),remember)
  folder=Path.home()/'Documents/Taller/Proyectos'
  if query and folder.is_dir():
   for path in sorted(folder.iterdir(),key=lambda p:p.name.casefold())[:120]:
    if path.is_dir() and not path.name.startswith('.') and matches(path.name):self.add('PROYECTO  '+path.name,lambda p=str(path):self.hub.bridge.OpenPath(p))
  if text.strip():self.add('PREGUNTAR A ÁGORA  '+text.strip(),lambda:self.ask(text.strip()))
  if self.results.count():self.results.setCurrentRow(0)
 def go(self,space):
  self.screen.page('workspace');self.screen.pages['workspace'].change(space)
 def activate(self):
  item=self.results.currentItem()
  if item:self.actions[item.data(Qt.ItemDataRole.UserRole)]()
 def ask(self,text):
  self.screen.query.setText(text);self.screen.send()
class Overview(QWidget):
 def __init__(self,screen):
  super().__init__();self.screen=screen;self.hub=screen.hub;self.signature=None
  v=QVBoxLayout(self);v.setContentsMargins(0,0,0,0);r=QHBoxLayout();v.addLayout(r);title=QLabel('VISTA GLOBAL  /  espacios y ventanas');title.setStyleSheet('font-size:20px;font-weight:bold;color:#377ba9');r.addWidget(title);r.addStretch();r.addWidget(button('Buscar · Meta + K',lambda:screen.page('palette')))
  self.scroll=QScrollArea();self.scroll.setWidgetResizable(True);v.addWidget(self.scroll,1);self.refresh()
 def refresh(self):
  names=[w.output_name for w in self.hub.windows];signature=repr([(key,m['screen'],m['space'],m['title']) for key,m in self.hub.native.clients.items()])+repr(names)
  if signature==self.signature:return
  self.signature=signature;old=self.scroll.takeWidget()
  if old:old.deleteLater()
  body=QWidget();grid=QGridLayout(body);grid.setSpacing(12);self.scroll.setWidget(body)
  columns=4 if len(names)>1 else 2
  for n,name in enumerate(names):
   for space in range(4):
    card=QFrame();card.setObjectName('card');v=QVBoxLayout(card);v.setContentsMargins(12,10,12,10)
    rows=[(k,m) for k,m in self.hub.native.clients.items() if m['screen']==name and m['space']==space]
    v.addWidget(button(name+' · Espacio '+str(space+1)+'  ('+str(len(rows))+')',lambda _,a=name,b=space:self.go(a,b)))
    for key,meta in rows:
     b=button(meta['title'][:45] or meta['app'],lambda _,k=key:self.hub.bridge.Select(k));b.setToolTip(meta['title']);v.addWidget(b)
    if not rows:
     empty=QLabel('Libre · abre una aplicación aquí');empty.setStyleSheet('color:#6a8498');v.addWidget(empty)
    v.addStretch();index=n*4+space;grid.addWidget(card,index//columns,index%columns)
 def go(self,name,space):
  target=next((w for w in self.hub.windows if w.output_name==name),None)
  if target:
   self.hub.foreground=True;target.page('workspace');target.pages['workspace'].change(space)
class Media(QWidget):
 def __init__(self,screen):
  super().__init__();self.screen=screen;v=QVBoxLayout(self);v.addWidget(QLabel('MULTIMEDIA  /  aplicaciones con MPRIS'));self.title=QLabel('Sin reproducción detectada');self.title.setWordWrap(True);self.title.setStyleSheet('font-size:24px;color:#377ba9');v.addWidget(self.title);r=QHBoxLayout();v.addLayout(r)
  for label,action in [('⏮ Anterior','previous'),('⏯ Pausa / seguir','play-pause'),('⏭ Siguiente','next')]:r.addWidget(button(label,lambda _,a=action:subprocess.Popen(['playerctl',a],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)))
  v.addWidget(button('Abrir YouTube',lambda:screen.hub.bridge.OpenWeb('https://www.youtube.com/')));v.addWidget(button('Ajustes de sonido',lambda:screen.page('system')));v.addStretch()
 def refresh(self,data):
  self.title.setText(data.get('title') or 'Sin reproducción detectada')
