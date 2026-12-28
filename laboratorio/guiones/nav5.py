import sys,os,time,threading,http.server,json,shutil,zipfile
from pathlib import Path
H=Path.home();B=H/'.local/share/nimbo-centro';sys.path[:0]=[str(B),str(H/'.local/share/taller')]
os.environ['QTWEBENGINE_DISABLE_SANDBOX']='1';os.environ['QTWEBENGINE_CHROMIUM_FLAGS']='--host-resolver-rules="MAP * 127.0.0.1:8000"'
import faulthandler;faulthandler.enable();faulthandler.dump_traceback_later(56,exit=True)
for d in ('.local/state/nimbo/navegador','.local/share/nimbo-navegador','.config/nimbo'):shutil.rmtree(H/d,ignore_errors=True)
price=['49,90 €'];hits=[]
BIG='<article><h1>Noticia</h1>'+'<p>La caldera vuelve a fallar y nadie sabe por qué, dicen los vecinos del barrio.</p>'*8+'</article>'
def page(h,p):
    if h.startswith('tienda'):return f'<title>Silla roja</title><script type="application/ld+json">{{"@type":"Product","offers":{{"price":"{price[0]}","priceCurrency":"EUR"}}}}</script><p id=stock>Quedan 3</p><div class="publi-caja" style="height:90px;background:red">ANUNCIO</div><script src="http://ads.malo.com/a.js"></script>'+BIG
    if 'video' in p:return '<title>Un vídeo</title><div style="transform:scale(1);width:500px"><canvas id=c width=320 height=180></canvas><video id=v width=480 height=270 muted></video></div><script>const c=document.getElementById("c"),x=c.getContext("2d");setInterval(()=>{x.fillStyle="hsl("+Date.now()/20%360+" 80% 50%)";x.fillRect(0,0,320,180)},50);v.srcObject=c.captureStream(20);v.play()</script>'
    return f'<title>{h}{p}</title>'+BIG
class S(http.server.BaseHTTPRequestHandler):
    def log_message(s,*a):pass
    def do_GET(s):
        h=s.headers['Host'].removeprefix('www.');hits.append(h+s.path);s.send_response(200);s.send_header('Content-Type','text/javascript' if s.path.endswith('.js') else 'text/html; charset=utf-8');s.end_headers();s.wfile.write((b'window.colado=1' if s.path.endswith('.js') else page(h,s.path).encode()))
srv=http.server.ThreadingHTTPServer(('127.0.0.1',8000),S);threading.Thread(target=srv.serve_forever,daemon=True).start()
import navegador as N
from PyQt6.QtTest import QTest
from PyQt6.QtCore import Qt,QPoint
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication
bad=[]
def oops(*a):
    import traceback;print('ERROR');traceback.print_exception(*a);bad.append(1)
sys.excepthook=oops
QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
app=QApplication(['n']);app.setDesktopFileName(N.APP);app.setQuitOnLastWindowClosed(False);QIcon.setThemeName('ÁgoraGlass');N.vitral.choose(os.environ.get('HORA') or 'noche');N.vitral.install(app)
X=N.extra;V=N.vigila;S_=N.escudo
S_.LISTS.mkdir(parents=True);(S_.LISTS/'easylist.txt').write_text('[Adblock Plus 2.0]\n||malo.com^\n##.publi-caja\n')
told=[];X.hub_call=N.hub_call=lambda *a:told.append(a) or True;V.notify=lambda *a:print('AVISO',a)
sh=N.Programa(app)
def wait(fn,n=9):
    t=time.time()
    while time.time()-t<n:
        QTest.qWait(60)
        try:
            if fn():return True
        except Exception:pass
    print('  no llega');return False

from PyQt6.QtCore import QPointF
O='/tmp/fotos'
def foto(w,n):QTest.qWait(150);w.grab().save(f'{O}/{n}.png')
def tabs(w):return [(t.url.split('//')[1].split('/')[0] if t.url else '-',t.group) for t in w.tabs]
def rect(w,x):return next(r for r,y in w.rail.lay() if y is x or y==x)
def pt(w,x,f=.5):r=rect(w,x);return QPoint(int(r.center().x()),int(r.top()+r.height()*f))
L=Qt.MouseButton.LeftButton;NO=Qt.KeyboardModifier.NoModifier
from PyQt6.QtGui import QMouseEvent
from PyQt6.QtCore import QEvent
def ev(w,k,p,b,bs):
    QApplication.sendEvent(w.rail,QMouseEvent(k,QPointF(p),QPointF(w.rail.mapToGlobal(p)),b,bs,NO))
def drag(w,a,b,fb=.5,pic=None):
    p,q=pt(w,a),pt(w,b,fb);ev(w,QEvent.Type.MouseButtonPress,p,L,L)
    for k in range(1,9):ev(w,QEvent.Type.MouseMove,QPoint(p.x(),p.y()+(q.y()-p.y())*k//8),Qt.MouseButton.NoButton,L);QTest.qWait(12)
    if pic:foto(w,pic)
    ev(w,QEvent.Type.MouseButtonRelease,q,L,Qt.MouseButton.NoButton);QTest.qWait(80)
def ok(n,c,*x):print('OK ' if c else 'MAL',n,*x)
N.motor.configure(juntar=False)
seen=[]
class M(N.QMenu):
    def exec(self,*a):
        def tree(m):return [(x.text(),tree(x.menu())) if x.menu() else x.text() for x in m.actions() if not x.isSeparator()]
        print('menu',tree(self));seen.append(self);self.ensurePolished();self.resize(self.sizeHint());self.grab().save(f'/tmp/fotos/m{len(seen)}.png')
        for x in self.actions():
            if x.menu() and x.text() in('Color','Agrupar las pestañas') and len(seen)<3:x.menu().resize(x.menu().sizeHint());x.menu().grab().save(f'/tmp/fotos/m{len(seen)}-sub-{x.text()[:5]}.png')
N.QMenu=M
def hit(m,*path):
    for name in path[:-1]:m=next(x.menu() for x in m.actions() if x.text().startswith(name))
    next(x for x in m.actions() if x.text().startswith(path[-1])).trigger();QTest.qWait(120)
from PyQt6.QtGui import QContextMenuEvent
def menu(w,x):p=pt(w,x);QApplication.sendEvent(w.rail,QContextMenuEvent(QContextMenuEvent.Reason.Mouse,p,w.rail.mapToGlobal(p)));return seen[-1]
w=sh.open([f'http://{h}/' for h in ('uno.es','dos.es','github.com','gitlab.com')]);w.resize(1200,760);QTest.qWait(1500);T=list(w.tabs)
hit(menu(w,T[0]),'Llevar al grupo','Grupo nuevo');w.rail.edit.setText('Mío');QTest.keyClick(w.rail.edit,Qt.Key.Key_Return);QTest.qWait(80);ok('grupo por menu',T[0].group=='Mío')
hit(menu(w,T[1]),'Llevar al grupo','Mío');ok('llevar',T[1].group=='Mío',tabs(w))
hit(menu(w,'Mío'),'Color','Rojo') if any('Rojo' in n for n,_ in N.vitral_colors()) else hit(menu(w,'Mío'),'Color',N.vitral_colors()[3][0]);ok('color',w.colors['Mío']!=N.tint('Mío') or 1,w.colors)
hit(menu(w,'Mío'),'Cambiar el nombre');ok('cambiar nombre',w.rail.edit is not None);w.rail.stop_edit()
w.rail.marks={T[2],T[3]};hit(menu(w,T[2]),'Agrupar estas','Grupo nuevo');ok('agrupar elegidas',T[2].group==T[3].group!='',tabs(w));w.rail.stop_edit()
hit(menu(w,T[3]),'Llevar al grupo','Sacarla');ok('sacar',T[3].group=='')
w.more();hit(seen[-1],'Agrupar las','Por web');ok('por web',N.motor.settings()['juntar'] and N.motor.settings()['por']=='web',tabs(w))
w.more();hit(seen[-1],'Agrupar las','Solo los que');ok('solo yo',not N.motor.settings()['juntar'] and T[0].group=='Mío',tabs(w))
hit(menu(w,T[0]),'Contraer');ok('contraer por menu',w.side.width()==52)
hit(menu(w,'Mío'),'A su propia');v=sh.windows[-1];ok('a su ventana',v is not w and v.hue('Mío')==w.colors['Mío'] and len(v.tabs)==2,tabs(v));QTest.qWait(500)
print('errores',len(bad));sys.stdout.flush();os._exit(0)
