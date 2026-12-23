"""Lightweight native city: one station per real role; couriers represent real task IDs."""
import math,re,time
from PyQt6.QtCore import Qt,QTimer,QRectF,QPointF,QSettings,pyqtSignal
from PyQt6.QtGui import QPainter,QColor,QPen,QFont,QLinearGradient,QPolygonF
from PyQt6.QtWidgets import QWidget,QMenu
ROLES=[('audit','LUPA','Revisión'),('forge','CÓDIGO','Proyectos y pruebas'),('web','NAVEGANTE','Navegador'),('files','ARCHIVO','Carpetas y archivos'),('docker','OPERADOR','Contenedores'),('system','VIGÍA','Estado del equipo'),('media','SONIDO','Reproducción'),('research','LECTOR','Documentos y fuentes')]
COLORS=['#4881ad','#a77c4a','#32949f','#bd6589','#8d70b4','#368e7a','#93a342','#6e91b4']
class City(QWidget):
 agentSelected=pyqtSignal(str)
 agentActivated=pyqtSignal(str)
 def __init__(self,parent=None):
  super().__init__(parent);self.state={};self.selected='';self.phase=0;self.boxes=[];self.jobs={};self.origins={};self.setMouseTracking(True);self.setMinimumHeight(210);self.setCursor(Qt.CursorShape.PointingHandCursor);self.motion=QSettings('Nimbo','Apariencia').value('animar_ciudad',True,type=bool)
  self.timer=QTimer(self);self.timer.timeout.connect(self.animate);self.timer.start(250) if self.motion else None
 def set_state(self,state):
  if state==self.state:return
  jobs={}
  for key,label in state.get('_labels',{}).items():
   for number in re.findall(r'(?:EN CURSO|EN COLA) #(\d+)',label):jobs[number]=key
  for number,key in jobs.items():
   if self.jobs.get(number)!=key:self.origins[number]=(self.jobs.get(number),time.monotonic())
  self.jobs=jobs;self.origins={n:v for n,v in self.origins.items() if n in jobs};self.state=dict(state);self.update()
 def working(self,key):return key in self.jobs.values()
 def animate(self):
  if self.motion and self.isVisible() and (self.jobs or self.state.get('_nimbo_busy')):self.phase+=1;self.update()
 def robot(self,p,x,y,color,active):
  p.setPen(QPen(QColor(color),1.2));p.setBrush(QColor('#ffffff'));p.drawRoundedRect(QRectF(x-10,y-9,20,19),6,6);p.drawLine(int(x),int(y-9),int(x),int(y-15));p.setBrush(QColor(color));p.drawEllipse(QRectF(x-1.6,y-18,3.2,3.2));p.drawEllipse(QRectF(x-5,y-2,2.7,2.7));p.drawEllipse(QRectF(x+3,y-2,2.7,2.7));p.drawLine(int(x-3),int(y+5),int(x+4),int(y+5));step=math.sin(self.phase*.8)*2 if active and self.motion else 0;p.drawLine(int(x-5),int(y+11),int(x-5+step),int(y+16));p.drawLine(int(x+5),int(y+11),int(x+5-step),int(y+16))
 def paintEvent(self,event):
  p=QPainter(self)
  try:
   p.setRenderHint(QPainter.RenderHint.Antialiasing);p.fillRect(self.rect(),QColor('#edf5f9'));cols=4 if self.width()>750 else 2;rows=math.ceil(len(ROLES)/cols);gap=14;cw=(self.width()-gap*(cols+1))/cols;ch=(self.height()-gap*(rows+1))/rows;self.boxes=[];dest={};center=(self.width()/2,self.height()/2)
   p.setPen(QPen(QColor('#d6e5ec'),18,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap));p.drawLine(18,int(center[1]),self.width()-18,int(center[1]));p.setPen(QPen(QColor('#fbfdff'),1.4,Qt.PenStyle.DashLine));p.drawLine(18,int(center[1]),self.width()-18,int(center[1]))
   for i,(key,name,detail) in enumerate(ROLES):
    x=gap+(i%cols)*(cw+gap);y=gap+(i//cols)*(ch+gap);box=QRectF(x,y,cw,ch);self.boxes.append((box,key));color=QColor(COLORS[i]);busy=self.working(key);label=self.state.get('_labels',{}).get(key,'En espera');waiting='CONFIRMACIÓN' in label
    p.setBrush(QColor('#ffffff'));p.setPen(QPen(color if key==self.selected or busy or waiting else QColor('#cfdee7'),1.5 if key==self.selected else 1));p.drawRoundedRect(box,13,13)
    p.setFont(QFont('Noto Sans',9,QFont.Weight.Bold));p.setPen(color);p.drawText(QRectF(x+11,y+7,cw-20,20),Qt.AlignmentFlag.AlignLeft,p.fontMetrics().elidedText(name,Qt.TextElideMode.ElideRight,int(cw-20)))
    bx=x+cw*.68;by=y+ch*.47;bh=max(21,min(65,ch*.36));bw=min(115,cw*.42)
    p.setPen(QPen(QColor('#afc9d9'),1));p.setBrush(QColor('#e4f0f8'));p.drawRoundedRect(QRectF(bx-bw/2,by-bh/2,bw,bh),4,4);p.setBrush(QColor('#f7fcff'));p.drawPolygon(QPolygonF([QPointF(bx-bw/2-3,by-bh/2),QPointF(bx,by-bh/2-9),QPointF(bx+bw/2+3,by-bh/2)]))
    for k in range(3):
     p.setPen(Qt.PenStyle.NoPen);p.setBrush(color.lighter(155) if busy and (self.phase+k)%3 else QColor('#c8dce8'));p.drawRoundedRect(QRectF(bx-bw*.34+k*bw*.25,by-5,bw*.16,10),2,2)
    rx=x+cw*.22;ry=y+ch*.54;self.robot(p,rx,ry,COLORS[i],busy);dest[key]=(rx,ry)
    p.setFont(QFont('Noto Sans',8));p.setPen(QColor('#678499'));status=label.replace('◌ EN ESPERA','En espera') if busy or waiting else 'En espera';p.drawText(QRectF(x+10,y+ch-24,cw-18,18),Qt.AlignmentFlag.AlignLeft,p.fontMetrics().elidedText(status,Qt.TextElideMode.ElideRight,int(cw-18)))
    if ch>125:p.drawText(QRectF(x+10,y+ch-45,cw-18,18),Qt.AlignmentFlag.AlignLeft,p.fontMetrics().elidedText(detail,Qt.TextElideMode.ElideRight,int(cw-18)))
   for number,key in self.jobs.items():
    previous,at=self.origins.get(number,(None,0));start=dest.get(previous,center);end=dest.get(key,center);f=min(1,(time.monotonic()-at)/1.4) if self.motion else 1
    if f<1:
     x=start[0]+(end[0]-start[0])*f;y=start[1]+(end[1]-start[1])*f;self.robot(p,x,y,COLORS[next(i for i,r in enumerate(ROLES) if r[0]==key)],True)
   p.setPen(QPen(QColor('#a9c8da'),1));p.setBrush(QColor('#dceffc' if self.state.get('_nimbo_busy') else '#f9fdff'));p.drawRoundedRect(QRectF(center[0]-40,center[1]-12,80,24),10,10);p.setFont(QFont('Noto Sans',8,QFont.Weight.Bold));p.setPen(QColor('#497391'));p.drawText(QRectF(center[0]-40,center[1]-12,80,24),Qt.AlignmentFlag.AlignCenter,'NIMBO')
  finally:p.end()
 def mousePressEvent(self,event):
  for rect,key in self.boxes:
   if rect.contains(event.position()):self.selected=key;self.update();self.agentSelected.emit(key);break
 def mouseDoubleClickEvent(self,event):
  for rect,key in self.boxes:
   if rect.contains(event.position()):self.agentActivated.emit(key);break
 def mouseMoveEvent(self,event):
  for rect,key in self.boxes:
   if rect.contains(event.position()):self.setToolTip(self.state.get('_labels',{}).get(key,'En espera')+' · clic: objetivo · doble clic: consulta rápida');break
 def contextMenuEvent(self,event):
  menu=QMenu(self);action=menu.addAction('Animar tareas reales');action.setCheckable(True);action.setChecked(self.motion)
  def toggle(value):self.motion=value;QSettings('Nimbo','Apariencia').setValue('animar_ciudad',value);self.timer.start(250) if value else self.timer.stop();self.update()
  action.toggled.connect(toggle);menu.exec(event.globalPos())
