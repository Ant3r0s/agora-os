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
def background(size):
 from PyQt6.QtGui import QRadialGradient
 p=QPixmap(size);p.fill(QColor(BG));q=QPainter(p)
 try:
  for x,y,r,color in [(.15,.16,.58,'#c3dff5'),(.83,.23,.55,'#e1d6f5'),(.59,.87,.63,'#cce8e7')]:
   g=QRadialGradient(size.width()*x,size.height()*y,size.width()*r);c=QColor(color);g.setColorAt(0,c);c.setAlpha(0);g.setColorAt(1,c);q.fillRect(p.rect(),g)
 finally:q.end()
 return p
GLYPHS={'control':'◎','chat':'◫','apps':'▦','agents':'⬡','files':'▤','models':'◈','voice':'◉','settings':'⚙','net':'⌁','calendar':'▣','health':'◇','exit':'⏻','window':'▥','sound':'♫','search':'⌕'}
def icon(name,size=64,color=CYAN):
 p=QPixmap(size,size);p.fill(Qt.GlobalColor.transparent);c=QPainter(p);c.setRenderHint(QPainter.RenderHint.Antialiasing);c.setPen(QPen(QColor(color),1.6));c.setBrush(QColor('#f6fcff'))
 pts=QPolygonF([QPointF(size*.5,size*.04),QPointF(size*.91,size*.27),QPointF(size*.91,size*.73),QPointF(size*.5,size*.96),QPointF(size*.09,size*.73),QPointF(size*.09,size*.27)])
 c.drawPolygon(pts);c.setPen(QColor(color));c.setFont(QFont('Noto Sans',int(size*.34),QFont.Weight.Medium));c.drawText(p.rect(),Qt.AlignmentFlag.AlignCenter,GLYPHS.get(name,'◈'));c.end();return QIcon(p)
