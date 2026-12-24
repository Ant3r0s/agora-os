"""Paleta compartida para las ventanas auxiliares de Ágora."""
import re
from PyQt6.QtCore import QObject,QEvent,QTimer
from PyQt6.QtGui import QPalette,QColor
from PyQt6.QtWidgets import QApplication,QWidget
DARK='#071b2b';LIGHT='#d4f4ff'
def convert(style):
 def replace(m):
  prop,value=m.group(1),m.group(2)
  if value.lower() in ('white','#fff','#ffffff'):value=DARK if 'background' in prop else LIGHT
  elif value.startswith('#'):
   v=value.lstrip('#')
   if len(v)==3:v=''.join(c*2 for c in v)
   if len(v)!=6:return m[0]
   brightness=sum(int(v[i:i+2],16) for i in (0,2,4))/3
   if 'background' in prop and brightness>160:value=DARK
   elif prop=='color' and brightness<120:value=LIGHT
  return prop+':'+value
 return re.sub(r'(?<![-\w])(background(?:-color)?|color)\s*:\s*(#[0-9a-fA-F]{3,8}|white)\b',replace,style)
class Filter(QObject):
 def eventFilter(self,obj,event):
  if event.type()==QEvent.Type.Show and isinstance(obj,QWidget) and not obj.property('nimboStyled'):
   obj.setProperty('nimboStyled',True)
   style=obj.styleSheet()
   if style:obj.setStyleSheet(convert(style))
  return False
def install(app):
 palette=app.palette()
 for role,col in [(QPalette.ColorRole.Window,DARK),(QPalette.ColorRole.Base,'#05131f'),(QPalette.ColorRole.AlternateBase,'#0e293b'),(QPalette.ColorRole.WindowText,LIGHT),(QPalette.ColorRole.Text,LIGHT),(QPalette.ColorRole.Button,'#143347'),(QPalette.ColorRole.ButtonText,LIGHT),(QPalette.ColorRole.Highlight,'#136276'),(QPalette.ColorRole.HighlightedText,'#e5fcff')]:palette.setColor(role,QColor(col))
 app.setPalette(palette)
 f=Filter(app);app.installEventFilter(f);app.nimbo_style_filter=f
