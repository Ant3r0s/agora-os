"""La página Buscar: programas, ventanas, ajustes, proyectos y cuentas."""
import ast,operator,math,json,subprocess,unicodedata
from pathlib import Path
from PyQt6.QtCore import Qt,QSize
from PyQt6.QtWidgets import QWidget,QVBoxLayout,QLineEdit,QListWidget,QListWidgetItem,QApplication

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
class Palette(QWidget):
 def __init__(self,screen):
  super().__init__();self.screen=screen;self.hub=screen.hub;v=QVBoxLayout(self);v.setContentsMargins(0,0,0,0);v.setSpacing(9)
  from vitral_piezas import label
  v.addWidget(label('Buscar','title'))
  self.query=QLineEdit();self.query.setAccessibleName('Buscar');self.query.setPlaceholderText('Un programa, una ventana, un proyecto, un ajuste… o una cuenta: = (125 + 50) * 1,21');v.addWidget(self.query)
  self.results=QListWidget();self.results.setIconSize(QSize(30,30));v.addWidget(self.results,1)
  v.addWidget(label('Escribe y pulsa Intro. Las cuentas se copian solas.','muted'))
  self.query.textChanged.connect(self.fill);self.query.returnPressed.connect(self.activate);self.results.itemActivated.connect(lambda *_:self.activate())
  data=json.loads(subprocess.check_output(['/usr/bin/python',str(Path.home()/'.local/share/taller/catalog.py')],timeout=5));self.apps=data;self.actions={};self.fill()
 def add(self,text,kind,fn,sign='',app=''):
  item=QListWidgetItem(text+('\n'+kind if kind else ''));key=str(len(self.actions));self.actions[key]=fn;item.setData(Qt.ItemDataRole.UserRole,key)
  from vitral_iconos import app_icon
  from vitral_ciudad import icon
  item.setIcon(app_icon(app) if app else icon(sign or 'agora'));self.results.addItem(item)
 def fill(self,text=''):
  self.results.clear();self.actions={};query=normalized(text.strip())
  if query.startswith('='):
   try:
    result=calculate(text.strip()[1:].strip().replace(',','.')).replace('.',',');self.add('= '+result,'Pulsa Intro para copiarlo',lambda:QApplication.clipboard().setText(result),'calculadora')
   except (ValueError,SyntaxError,ZeroDivisionError,OverflowError) as e:self.add('Esa cuenta no sale',str(e) if type(e) is ValueError else 'Repasa los números y los paréntesis',lambda:None,'calculadora')
   self.results.setCurrentRow(0);return
  def matches(name):return all(word in normalized(name) for word in query.split())
  for key,meta in self.hub.native.clients.items():
   place='Ventana abierta en el espacio '+str(meta['space']+1)+(' del portátil' if meta['screen'].startswith('eDP') else ' de la pantalla de fuera')
   if matches(meta['title']+' '+place):self.add(meta['title'],place,lambda k=key:self.hub.bridge.Select(k),app=meta['app'])
  for app in self.apps if query else ():
   if matches(app['name']+' '+app.get('description','')):self.add(app['name'],'Programa',lambda a=app:self.hub.native.launch(a,self.screen),app=app['id'])
  from isla_lupa import PLACES
  for name,words,order,sign,_color in PLACES:
   if matches(name+' '+words):self.add(name,'En Ágora',lambda o=order:self.hub.bridge.Ir(o),sign)
  for name,fn,sign in (('Navegador',lambda:self.screen.open_pin('org.nimbo.Navegador'),'navegador'),('Recuperar la última ventana cerrada',lambda:self.hub.recogida.back() or self.screen.toast('Cristales','No hay ninguna ventana que recuperar.'),'m_restore'),
                       ('La gota: qué hacer con el texto elegido',lambda:__import__('datos').command(['gdbus','call','--session','--dest','org.nimbo.Gota','--object-path','/Gota','--method','org.nimbo.Gota.Mostrar']),'agora'),('Copiar texto de la pantalla',self.hub.copy_text,'m_copy')):
   if matches(name):self.add(name,'En Ágora',fn,sign)
  if query:
   from control_pc import find
   for name,about,sign,fn in find(self.screen,query):self.add(name,about,fn,sign)
  for n in range(4):
   if matches('Espacio '+str(n+1)):self.add('Espacio '+str(n+1),'Ir a ese espacio',lambda i=n:self.go(i),'m_spaces')
  import nimbo_mesas,mesas_vista
  for m in nimbo_mesas.load():
   if matches('mesa '+m['nombre']):self.add(m['nombre'],'Mesa: monta el proyecto entero',lambda i=m['id']:mesas_vista.mount(self.hub,i,lambda t:self.screen.toast('Mesas',t)),'pizarra')
  folder=Path.home()/'Documents/Taller/Proyectos'
  if query and folder.is_dir():
   for path in sorted(folder.iterdir(),key=lambda p:p.name.casefold())[:120]:
    if path.is_dir() and not path.name.startswith('.') and matches(path.name):self.add(path.name,'Proyecto',lambda p=str(path):self.hub.bridge.OpenPath(p),'archivos')
  if len(query)>1:
   def remember(t=text.strip()):
    sheet=self.screen.open_compa('recuerdos');sheet.input.setText(t);sheet.look()
   self.add('Buscar «'+text.strip()+'» en tus recuerdos','Lo que has visto en pantalla',remember,'memoria')
  if text.strip():self.add('Preguntar a Ágora: '+text.strip(),'Te contesta aquí mismo',lambda:self.ask(text.strip()),'agora')
  if self.results.count():self.results.setCurrentRow(0)
 def go(self,space):
  self.screen.page('workspace');self.screen.pages['workspace'].change(space)
 def activate(self):
  item=self.results.currentItem()
  if item:self.actions[item.data(Qt.ItemDataRole.UserRole)]()
 def ask(self,text):
  self.screen.query.setText(text);self.screen.send()
