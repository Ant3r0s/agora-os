"""Bounded native visual replies. Parses data; never executes model-provided code."""
import json,re,math,csv,io,hashlib
from html import escape
from pathlib import Path
from PyQt6.QtCore import QUrl,Qt,QByteArray
from PyQt6.QtGui import QImage,QPainter,QTextDocument
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import QTextBrowser,QFileDialog,QApplication
ROOT=Path.home()/'Documents/Taller/Proyectos'
def text(value):return escape(re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]','',str(value))[:100])
def svg_spec(data):
 if not isinstance(data,dict):raise ValueError('Se requiere un objeto de datos')
 kind=data.get('type','bar');title=text(data.get('title',''));parts=[];w=720;h=360
 if kind in ('bar','line','pie'):
  labels=data.get('labels',[]);values=data.get('values',[])
  if not 1<=len(values)<=24 or len(labels)!=len(values) or any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or abs(v)>1e12 for v in values):raise ValueError('Datos no válidos')
  maxv=max(max(values),0);minv=min(min(values),0);span=max(1,maxv-minv);y=lambda value:290-(value-minv)/span*215
  if kind=='pie':
   if any(v<0 for v in values) or sum(values)<=0:raise ValueError('El gráfico circular requiere valores positivos')
   angle=-math.pi/2;total=sum(values)
   for i,(label,value) in enumerate(zip(labels,values)):
    end=angle+value/total*2*math.pi;color=['#317dc6','#51b6bf','#8771bd','#dfae65','#df7f9d'][i%5]
    if value==total:parts.append(f'<circle cx="220" cy="195" r="105" fill="{color}"/>')
    elif value>0:parts.append(f'<path d="M220 195 L{220+105*math.cos(angle):.2f} {195+105*math.sin(angle):.2f} A105 105 0 {int(end-angle>math.pi)} 1 {220+105*math.cos(end):.2f} {195+105*math.sin(end):.2f} Z" fill="{color}"/>')
    angle=end
    if i<12:parts.append(f'<text x="380" y="{75+i*22}" fill="{color}">{text(label)} · {value:g}</text>')
  else:
   for j in range(5):
    value=minv+span*j/4;yy=y(value);parts.append(f'<path d="M62 {yy:.1f}H698" stroke="#d8e6ee"/><text x="8" y="{yy+4:.1f}">{value:.3g}</text>')
   points=[];step=620/len(values)
   for i,(label,value) in enumerate(zip(labels,values)):
    x=78+(i+.5)*step;yy=y(value)
    if kind=='bar':parts.append(f'<rect x="{x-step*.32:.1f}" y="{min(yy,y(0)):.1f}" width="{max(4,step*.64):.1f}" height="{max(1,abs(y(0)-yy)):.1f}" rx="4" fill="#438dd1"/>')
    points.append(f'{x:.1f},{yy:.1f}');parts.append(f'<text x="{x:.1f}" y="320" text-anchor="middle">{text(str(label)[:12])}</text>')
   if kind=='line':parts.append('<polyline points="'+' '.join(points)+'" fill="none" stroke="#408ac5" stroke-width="3"/>')
 elif kind=='flow':
  nodes=data.get('nodes',[]);edges=data.get('edges',[])
  if not 1<=len(nodes)<=16 or len(edges)>32:raise ValueError('Esquema demasiado grande')
  ids=[str(n['id']) for n in nodes]
  if len(set(ids))!=len(ids):raise ValueError('IDs repetidos')
  h=95+math.ceil(len(nodes)/3)*110;positions={key:(20+(i%3)*235,65+(i//3)*110) for i,key in enumerate(ids)}
  for edge in edges:
   a,b=str(edge[0]),str(edge[1])
   if a not in positions or b not in positions:raise ValueError('Enlace sin nodo')
   ax,ay=positions[a];bx,by=positions[b];parts.append(f'<path d="M{ax+105} {ay+64} L{bx+105} {by}" fill="none" stroke="#6e9eb9" stroke-width="2" marker-end="url(#arrow)"/>')
  for node in nodes:
   x,y=positions[str(node['id'])];parts.append(f'<rect x="{x}" y="{y}" width="210" height="64" rx="13" fill="#edf6ff" stroke="#95bdd4"/><text x="{x+105}" y="{y+36}" text-anchor="middle">{text(str(node.get("label",node["id"]))[:25])}</text>')
 else:raise ValueError('Tipo visual desconocido')
 return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"><defs><marker id="arrow" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0 0L7 3.5L0 7Z" fill="#6e9eb9"/></marker></defs><rect width="100%" height="100%" rx="16" fill="#fbfdff"/><g font-family="sans-serif" font-size="13" fill="#29485f"><text x="24" y="32" font-size="20" font-weight="bold">{title}</text>'+''.join(parts)+'</g></svg>').encode()
def mermaid_spec(source):
 nodes={key:label for key,label in re.findall(r'([A-Za-z][A-Za-z0-9_]*)\[([^\]]{1,100})\]',source)};edges=[]
 pattern=r'([A-Za-z][A-Za-z0-9_]*)(?:\[([^\]]{1,100})\])?\s*--+>\s*([A-Za-z][A-Za-z0-9_]*)(?:\[([^\]]{1,100})\])?'
 for a,la,b,lb in re.findall(pattern,source):nodes[a]=la or nodes.get(a,a);nodes[b]=lb or nodes.get(b,b);edges.append([a,b])
 if not nodes:raise ValueError('Usa un flowchart con nodos A[texto] --> B[texto]')
 return {'type':'flow','nodes':[{'id':k,'label':v.strip('"')} for k,v in nodes.items()],'edges':edges,'title':'Esquema'}
class RichBubble(QTextBrowser):
 def __init__(self):super().__init__();self._images={};self.visuals=[];self.raw=''
 def loadResource(self,kind,url):
  if url.toString() in self._images:return self._images[url.toString()]
  if url.isLocalFile():
   p=Path(url.toLocalFile())
   try:
    if ROOT.resolve() in p.resolve().parents and p.suffix.lower() in ('.png','.jpg','.jpeg','.svg') and p.stat().st_size<4_000_000:return QImage(str(p))
   except OSError:pass
  return None
 def set_reply(self,raw):
  self.raw=raw;self.visuals=[];self.setToolTip('Clic derecho: guardar visual SVG o copiar tabla CSV')
  def replace(match):
   lang,source=match.groups()
   try:
    if len(source)>20000:raise ValueError('Visual demasiado grande')
    data=mermaid_spec(source) if lang=='mermaid' else json.loads(source);svg=svg_spec(data);key='nimbo:'+hashlib.sha256(svg).hexdigest();image=QImage(720,max(1,QSvgRenderer(QByteArray(svg)).defaultSize().height()),QImage.Format.Format_ARGB32_Premultiplied);image.fill(Qt.GlobalColor.transparent);p=QPainter(image)
    try:QSvgRenderer(QByteArray(svg)).render(p)
    finally:p.end()
    if len(self._images)>12:self._images.clear()
    self._images[key]=image;self.document().addResource(QTextDocument.ResourceType.ImageResource,QUrl(key),image);self.visuals.append(svg)
    return '\n![Visual]('+key+')\n'
   except (ValueError,TypeError,KeyError,OverflowError):return match[0]
  markdown=re.sub(r'```(nimbo-chart|nimbo-flow|mermaid)\s*\n(.*?)```',replace,raw,flags=re.S)
  self.document().setMarkdown(markdown,QTextDocument.MarkdownFeature.MarkdownDialectGitHub|QTextDocument.MarkdownFeature.MarkdownNoHTML)
 def contextMenuEvent(self,event):
  menu=self.createStandardContextMenu()
  if self.visuals:
   for i in range(len(self.visuals)):menu.addAction('Guardar visual '+str(i+1)+' como SVG…',lambda checked=False,index=i:self.export_svg(index))
  if '|' in self.raw:menu.addAction('Copiar primera tabla como CSV',self.copy_csv)
  menu.exec(event.globalPos())
 def export_svg(self,index=0):
  name,_=QFileDialog.getSaveFileName(self,'Guardar visual',str(ROOT/'visual.svg'),'SVG (*.svg)')
  if name:Path(name).write_bytes(self.visuals[index])
 def copy_csv(self):
  rows=[]
  for line in self.raw.splitlines():
   if line.strip().startswith('|') and not re.fullmatch(r'[| :\-]+',line.strip()):rows.append([c.strip() for c in line.strip().strip('|').split('|')])
   elif rows:break
  out=io.StringIO();csv.writer(out).writerows(rows);QApplication.clipboard().setText(out.getvalue())
VISUAL_PROMPT=''' Si el usuario pide una gráfica dentro del chat, puedes emitir un bloque nimbo-chart con JSON {"type":"bar" o "line" o "pie","title":"...","labels":[...],"values":[números]}. Para esquemas usa nimbo-flow con {"type":"flow","title":"...","nodes":[{"id":"a","label":"..."}],"edges":[["a","b"]]}. Los bloques van delimitados por triples acentos graves. Tablas: Markdown estándar. No inventes datos; si son un ejemplo dilo. El visor dibuja los datos automáticamente; no afirmes haber guardado archivos sin una acción real.'''
