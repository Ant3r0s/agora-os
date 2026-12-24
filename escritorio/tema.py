from PyQt6.QtGui import QColor,QIcon,QPainter,QPen,QFont,QPixmap,QPolygonF,QLinearGradient,QBrush
from PyQt6.QtCore import Qt,QPointF
INK='#243d55';MUTED='#657d91';CYAN='#357fbc';BG='#edf4fa';LINE='#c9dce9'
STYLE="""
QWidget{background:transparent;color:#243d55;font:12px "Noto Sans";}
QWidget#shell{background:#edf4fa;} QFrame#card{background:rgba(255,255,255,205);border:1px solid #d5e4ee;border-radius:16px;}
QLabel#eyebrow{color:#597e99;font:10px "Noto Sans";font-weight:bold;letter-spacing:1px;}
QLabel#title{font:22px "Noto Sans";font-weight:bold;color:#23455f;}
QLabel#muted{color:#657f94;font-size:11px;} QLabel#metric{font:24px "Noto Sans";font-weight:bold;color:#307ba9;}
QPushButton{background:rgba(255,255,255,210);border:1px solid #c8dce9;border-radius:9px;padding:8px 11px;color:#365b77;font-weight:bold;}
QPushButton:hover{background:#e8f4ff;border-color:#76acd1;color:#174e77;}
QPushButton:pressed{background:#d5e9f8;} QPushButton:checked,QPushButton#primary{background:#dceffc;border:1px solid #77afd6;color:#184d74;}
QPushButton:disabled{color:#91a2ae;border-color:#dbe5ed;} QPushButton#danger{background:#fff0f2;border:1px solid #e8afbe;color:#a23f5c;}
QLineEdit,QPlainTextEdit,QTextBrowser,QTextEdit{background:rgba(255,255,255,225);border:1px solid #ccdfe9;border-radius:10px;color:#28465e;padding:9px;selection-background-color:#b8dafa;}
QLineEdit:focus,QPlainTextEdit:focus{border-color:#6eacd6;}
QScrollArea{border:0;background:transparent;} QScrollArea>QWidget>QWidget{background:transparent;}
QScrollBar:vertical{background:transparent;width:6px;border:0;}QScrollBar::handle:vertical{background:#bacfdc;min-height:20px;border-radius:3px;}QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0;}
QListWidget{background:transparent;border:0;outline:0;}QListWidget::item{padding:9px;border-bottom:1px solid #dae7ef;}QListWidget::item:selected{background:#e0effb;border:1px solid #8cbad8;border-radius:7px;}
QComboBox,QSpinBox{background:#fafdff;border:1px solid #c5dae8;border-radius:8px;padding:7px;color:#35566e;}QComboBox QAbstractItemView{background:#fbfdff;color:#294a63;selection-background-color:#d9ecfb;}
QCheckBox{color:#5d7b91;} QTabWidget::pane{border:0;} QToolTip{background:#fafdff;color:#30516b;border:1px solid #abc8db;padding:6px;}
QProgressBar{border:0;background:#dce8f0;height:5px;border-radius:3px;font-size:1px;}QProgressBar::chunk{background:#75b5d7;border-radius:3px;}
QMenu{background:#f8fcff;border:1px solid #c4d9e7;padding:5px;}QMenu::item{padding:8px 18px;}QMenu::item:selected{background:#deeffb;}
"""
DARK='''
QWidget{background:transparent;color:#c7d2de;font:12px "Noto Sans";}
QWidget#shell{background:#0a0e13;}
QFrame#card{background:rgba(17,23,31,225);border:1px solid #30202a;border-radius:14px;}
QLabel#eyebrow{color:#d0414f;font:10px "Noto Sans";font-weight:bold;letter-spacing:2px;}
QLabel#title{font:22px "Noto Sans";font-weight:bold;color:#e7edf3;}
QLabel#muted{color:#6d7d8c;font-size:11px;}
QLabel#metric{font:24px "Noto Sans";font-weight:bold;color:#ff5a5a;}
QLabel#mono,QPlainTextEdit#mono,QTextBrowser#mono{font-family:"Noto Sans Mono","JetBrains Mono","DejaVu Sans Mono",monospace;color:#9fe0c4;}
QPushButton{background:#131b24;border:1px solid #28333f;border-radius:8px;padding:8px 11px;color:#b9c6d4;font-weight:bold;}
QPushButton:hover{background:#1b2531;border-color:#c23b4a;color:#ff8a8a;}
QPushButton:pressed{background:#241016;}
QPushButton:checked,QPushButton#primary{background:#2a1017;border:1px solid #ff3b3b;color:#ff7373;}
QPushButton:disabled{color:#4b5661;border-color:#222c36;}
QPushButton#danger{background:#2a1017;border:1px solid #d0414f;color:#ff7a7a;}
QPushButton#ok{border-color:#2f7d5b;color:#7fe0b0;}
QLineEdit,QPlainTextEdit,QTextBrowser,QTextEdit{background:#0d131a;border:1px solid #273340;border-radius:9px;color:#c4d0dc;padding:9px;selection-background-color:#5a1f29;}
QLineEdit:focus,QPlainTextEdit:focus{border-color:#c23b4a;}
QScrollArea{border:0;background:transparent;}QScrollArea>QWidget>QWidget{background:transparent;}
QScrollBar:vertical{background:transparent;width:7px;border:0;}QScrollBar::handle:vertical{background:#33424f;min-height:22px;border-radius:3px;}QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0;}
QScrollBar:horizontal{background:transparent;height:7px;border:0;}QScrollBar::handle:horizontal{background:#33424f;border-radius:3px;}QScrollBar::add-line:horizontal,QScrollBar::sub-line:horizontal{width:0;}
QListWidget{background:transparent;border:0;outline:0;}QListWidget::item{padding:9px;border-bottom:1px solid #1c2630;color:#b9c6d4;}QListWidget::item:selected{background:#241017;border:1px solid #c23b4a;border-radius:7px;color:#ffd0d0;}
QComboBox,QSpinBox{background:#0d131a;border:1px solid #273340;border-radius:8px;padding:7px;color:#c4d0dc;}QComboBox QAbstractItemView{background:#0d131a;color:#c4d0dc;selection-background-color:#3a1620;}
QCheckBox{color:#9aa8b6;}QTabWidget::pane{border:0;}
QToolTip{background:#0d131a;color:#c4d0dc;border:1px solid #c23b4a;padding:6px;}
QProgressBar{border:0;background:#1a222c;height:5px;border-radius:3px;font-size:1px;}QProgressBar::chunk{background:#d0414f;border-radius:3px;}
QTableWidget{background:#0d131a;alternate-background-color:#111823;border:1px solid #273340;border-radius:10px;color:#c0ccd8;gridline-color:#1c2630;}
QTableWidget::item{padding:6px;}QTableWidget::item:selected{background:#2a1017;color:#ffd0d0;}
QHeaderView::section{background:#141b24;color:#d0414f;border:0;padding:7px;font-weight:bold;}
QMenu{background:#0d131a;border:1px solid #2a3744;padding:5px;color:#c4d0dc;}QMenu::item{padding:8px 18px;}QMenu::item:selected{background:#2a1017;}
'''
from habitat import palette, background
STYLE=palette(STYLE)
DARK=palette(DARK, True)
GLYPHS={'control':'◎','chat':'◫','apps':'▦','agents':'⬡','files':'▤','models':'◈','voice':'◉','settings':'⚙','net':'⌁','calendar':'▣','health':'◇','exit':'⏻','window':'▥','sound':'♫','search':'⌕'}
def icon(name,size=64,color=CYAN):
 p=QPixmap(size,size);p.fill(Qt.GlobalColor.transparent);c=QPainter(p);c.setRenderHint(QPainter.RenderHint.Antialiasing);c.setPen(QPen(QColor(color),1.6));c.setBrush(QColor('#f6fcff'))
 pts=QPolygonF([QPointF(size*.5,size*.04),QPointF(size*.91,size*.27),QPointF(size*.91,size*.73),QPointF(size*.5,size*.96),QPointF(size*.09,size*.73),QPointF(size*.09,size*.27)])
 c.drawPolygon(pts);c.setPen(QColor(color));c.setFont(QFont('Noto Sans',int(size*.34),QFont.Weight.Medium));c.drawText(p.rect(),Qt.AlignmentFlag.AlignCenter,GLYPHS.get(name,'◈'));c.end();return QIcon(p)

def tray_icon(item):
 """Icono de bandeja: tema, archivo, carpeta propia de la aplicación, dibujo enviado y, si no hay nada, su inicial."""
 from pathlib import Path
 from PyQt6.QtCore import QSize
 from PyQt6.QtGui import QImage
 name=item.get('icon') or ''
 def usable(ico):return not ico.isNull() and not ico.pixmap(QSize(22,22)).isNull()
 if name.startswith('/') and Path(name).is_file():
  ico=QIcon(name)
  if usable(ico):return ico
 folder=Path(item['folder']) if item.get('folder') else None
 if name and folder and folder.is_dir():
  found=[p for ext in ('svg','png','xpm') for p in folder.rglob(name+'.'+ext)][:40]
  if found:
   ico=QIcon(str(max(found,key=lambda p:p.stat().st_size)))
   if usable(ico):return ico
 # hasThemeIcon evita el dibujo genérico con «!» que devuelve el tema cuando no conoce el nombre.
 if name and QIcon.hasThemeIcon(name):
  ico=QIcon.fromTheme(name)
  if usable(ico):return ico
 if item.get('pixmap'):
  import array,sys
  w,h,data=item['pixmap'];words=array.array('I',data)
  if sys.byteorder=='little':words.byteswap()
  image=QImage(words.tobytes(),w,h,w*4,QImage.Format.Format_ARGB32).copy()
  if not image.isNull():return QIcon(QPixmap.fromImage(image))
 p=QPixmap(64,64);p.fill(Qt.GlobalColor.transparent);c=QPainter(p);c.setRenderHint(QPainter.RenderHint.Antialiasing);c.setPen(Qt.PenStyle.NoPen);title=(item.get('title') or '?').strip()
 c.setBrush(QColor(('#4d91bd','#7d62ad','#3c9d8f','#c4608f','#c9822b')[sum(map(ord,title))%5]));c.drawRoundedRect(4,4,56,56,16,16);c.setPen(QColor('#ffffff'));f=QFont('Noto Sans',26);f.setBold(True);c.setFont(f);c.drawText(p.rect(),Qt.AlignmentFlag.AlignCenter,title[:1].upper() or '?');c.end();return QIcon(p)

def dark_background(size):
 from PyQt6.QtGui import QRadialGradient
 p=QPixmap(size);p.fill(QColor('#0a0e13'));q=QPainter(p)
 try:
  for x,y,r,color,a in [(.12,.10,.55,'#c23b4a',46),(.88,.92,.6,'#1f8f7e',30),(.5,.5,.9,'#13202b',40)]:
   g=QRadialGradient(size.width()*x,size.height()*y,size.width()*r);c=QColor(color);c.setAlpha(a);g.setColorAt(0,c);c2=QColor(color);c2.setAlpha(0);g.setColorAt(1,c2);q.fillRect(p.rect(),g)
  q.setPen(QPen(QColor(120,150,170,13),1))
  for yy in range(0,size.height(),3):q.drawLine(0,yy,size.width(),yy)
 finally:q.end()
 return p

# ===== Hábitat: tarjetas unificadas, glass y estados de ratón =====
# Radios coherentes en todo el SO: panel 18 · tarjeta/glass 16 · baldosa 14 · rail 12 · prompt 13 · pestañas 9
_HAB_LIGHT = '''
QFrame#habitatRail{background:rgba(255,255,255,120);border:1px solid rgba(168,193,172,90);border-radius:20px;}
QFrame#habitatRail QPushButton{text-align:left;background:rgba(251,253,246,110);border:1px solid rgba(125,155,135,46);border-radius:12px;padding:9px 11px;color:#23483f;font-weight:600;}
QFrame#habitatRail QPushButton:hover{background:#f4faf2;border-color:#8fb49b;color:#16362d;}
QFrame#habitatRail QPushButton:checked{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #e6f2e6,stop:1 #d4e7d6);border:1px solid #8eac96;color:#1c4a3f;}
QFrame#habitatRail QPushButton#habitatLegacy{background:rgba(211,165,118,70);border-color:#bf9e7d;color:#74472f;font-weight:700;}
QFrame#habitatRail QPushButton#habitatLegacy:hover{background:#f0ddc7;border-color:#c98b56;}
QFrame#habitatMain{background:qlineargradient(x1:0,y1:0,x2:0.9,y2:1,stop:0 rgba(255,255,255,232),stop:0.65 rgba(244,249,242,205),stop:1 rgba(224,238,225,188));border:1px solid rgba(255,255,255,235);border-radius:18px;}
QFrame#habitatGlass{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 rgba(255,255,255,214),stop:1 rgba(240,247,236,170));border:1px solid rgba(168,193,172,130);border-radius:16px;}
QFrame#card{border-radius:16px;}
QTableWidget{background:rgba(255,255,255,205);border:1px solid #d5e4ee;border-radius:12px;}
QPushButton#habitatTile{text-align:left;background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 rgba(246,251,243,220),stop:1 rgba(226,238,224,196));border:1px solid rgba(168,193,172,150);border-radius:14px;padding:13px;color:#23483f;font-weight:600;}
QPushButton#habitatTile:hover{background:#ffffff;border:1px solid #7fb193;color:#15372c;}
QLabel#habitatGreeting{font-size:34px;font-weight:650;color:#17352c;}
QLineEdit#habitatPrompt{background:rgba(255,255,255,235);border:1px solid #9db8a7;border-radius:13px;padding:11px 13px;}
QLineEdit#habitatPrompt:focus{border:1px solid #5fa07f;background:#ffffff;}
QTabWidget#habitatSummary QTabBar::tab{background:rgba(248,250,242,150);color:#36594e;border:1px solid #c5d6c6;border-radius:9px;padding:6px 13px;margin:2px;}
QTabWidget#habitatSummary QTabBar::tab:selected{background:#dbe9d9;border-color:#99b7a3;color:#1c4a3f;}
QToolButton#habitatGrip{background:#dcece0;color:#265e50;border:1px solid #8eac98;border-radius:7px;padding:0;}
QSplitter::handle:horizontal:hover{background:#99b8a4;}
'''
# Legacy = sala de guerra: rojo frío y duro sobre negro, bordes que cortan, nada de brasa.
_HAB_DARK = '''
QFrame#habitatRail{background:rgba(10,7,10,160);border:1px solid rgba(255,40,60,45);border-radius:20px;}
QFrame#habitatRail QPushButton{text-align:left;background:rgba(14,10,14,210);border:1px solid #3a0d18;border-radius:12px;padding:9px 11px;color:#d7c3c6;font-weight:600;letter-spacing:.5px;}
QFrame#habitatRail QPushButton:hover{background:#190a10;border-color:#ff2238;color:#ff6b7e;}
QFrame#habitatRail QPushButton:checked{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #2a0610,stop:1 #140308);border:1px solid #ff2238;color:#ff6b7e;}
QFrame#habitatRail QPushButton#habitatLegacy{background:rgba(255,30,50,30);border:1px solid #ff2238;color:#ff6b7e;font-weight:800;letter-spacing:1px;}
QFrame#habitatRail QPushButton#habitatLegacy:hover{background:rgba(255,30,50,65);color:#ff8a96;}
QFrame#habitatMain{background:qlineargradient(x1:0,y1:0,x2:0.9,y2:1,stop:0 rgba(13,8,11,235),stop:1 rgba(6,6,10,242));border:1px solid rgba(255,40,60,60);border-radius:18px;}
QFrame#habitatGlass{background:rgba(10,8,12,225);border:1px solid rgba(255,40,60,50);border-radius:16px;}
QFrame#card{background:rgba(12,8,12,228);border:1px solid #4a121e;border-radius:16px;}
QLineEdit,QPlainTextEdit,QTextBrowser{background:#0b0710;border-color:#4a121e;}
QPushButton#habitatTile{text-align:left;background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 rgba(20,10,14,235),stop:1 rgba(10,6,9,235));border:1px solid #4a121e;border-radius:14px;padding:13px;color:#e4cdce;font-weight:600;}
QPushButton#habitatTile:hover{background:#230910;border:1px solid #ff2238;color:#ff8a96;}
QLabel#habitatGreeting{font-size:34px;font-weight:700;color:#ff5667;letter-spacing:1px;}
QLineEdit#habitatPrompt{background:#0b0710;border:1px solid #4a121e;border-radius:13px;padding:11px 13px;color:#e4cdce;}
QLineEdit#habitatPrompt:focus{border:1px solid #ff2238;background:#120810;}
QTabWidget#habitatSummary QTabBar::tab{background:#140308;color:#e0b8bc;border:1px solid #4a121e;border-radius:9px;padding:6px 13px;margin:2px;}
QTabWidget#habitatSummary QTabBar::tab:selected{background:#2a0610;border-color:#ff2238;color:#ff6b7e;}
QToolButton#habitatGrip{background:#2a0610;color:#ff6b7e;border:1px solid #ff2238;border-radius:7px;padding:0;}
QSplitter::handle:horizontal:hover{background:#ff2238;}
'''
STYLE += _HAB_LIGHT
DARK += _HAB_DARK

# Chrome (avisos, salud, toast): antes iban en azul fijo por cada sitio; ahora van con el tema.
STYLE += '''
QLabel#toast{background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 rgba(255,255,255,242),stop:1 rgba(240,247,236,225));color:#23483f;border:1px solid rgba(168,193,172,150);border-radius:14px;padding:12px;}
QFrame#healthbar{background:rgba(240,247,236,220);border:1px solid #9db8a7;border-radius:12px;}
QFrame#askbar,QFrame#ask{background:rgba(255,246,222,232);border:1px solid #d9a24a;border-radius:12px;}
'''
DARK += '''
QLabel#toast{background:rgba(12,8,12,238);color:#e4cdce;border:1px solid #ff2238;border-radius:14px;padding:12px;}
QFrame#healthbar{background:rgba(12,8,12,228);border:1px solid #4a121e;border-radius:12px;}
QFrame#askbar,QFrame#ask{background:rgba(42,10,16,238);border:1px solid #ff2238;border-radius:12px;}
'''
