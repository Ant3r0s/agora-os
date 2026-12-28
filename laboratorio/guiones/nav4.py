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
w=sh.open([f'http://{h}/' for h in ('uno.es','dos.es','tres.es','cuatro.es','cinco.es','seis.es')]);w.resize(1200,760);wait(lambda:len(w.tabs)==6 and all(t.load==100 for t in w.tabs));QTest.qWait(600)
T=list(w.tabs)
ok('ancha',w.rail.width()>=200,w.rail.width(),w.b_side.text());foto(w,'1-ancha')
QTest.mouseClick(w.b_side,L);QTest.qWait(200);ok('contraida',w.side.width()==52 and N.motor.settings()['estrecha']);foto(w,'2-contraida')
w.resize(700,600);QTest.qWait(200);ok('pequena estrecha',w.side.width()==52);w.flip_side();QTest.qWait(100);ok('pequena extendida',w.side.width()==206 and N.motor.settings()['estrecha'])
w.resize(1200,760);QTest.qWait(200);ok('grande recuerda',w.side.width()==52)
QTest.keyClick(w,Qt.Key.Key_B,Qt.KeyboardModifier.ControlModifier);QTest.qWait(150);ok('ctrl+b',w.side.width()==206,w.side.width())
if w.side.width()!=206:w.flip_side()
drag(w,T[2],T[0],.5,'3-arrastrando');ok('encima = grupo',T[2].group and T[2].group==T[0].group,tabs(w));ok('editando',w.rail.edit is not None)
if w.rail.edit:w.rail.edit.setText('Mi casa');foto(w,'4-nombre');QTest.keyClick(w.rail.edit,Qt.Key.Key_Return);QTest.qWait(150)
ok('nombre',T[0].group=='Mi casa'==T[2].group and w.rail.edit is None,tabs(w))
drag(w,T[3],'Mi casa',.6);ok('sobre cabecera entra',T[3].group=='Mi casa',tabs(w))
drag(w,T[3],T[5],.95);ok('sale al soltarla fuera',T[3].group=='',tabs(w))
QTest.mouseClick(w.rail,L,Qt.KeyboardModifier.NoModifier,pt(w,T[4]));QTest.mouseClick(w.rail,L,Qt.KeyboardModifier.ControlModifier,pt(w,T[5]));ok('elegidas',w.rail.marks=={T[4],T[5]});foto(w,'5-elegidas')
w.new_group([T[4],T[5]]);w.rail.edit.setText('Trabajo');QTest.keyClick(w.rail.edit,Qt.Key.Key_Return);QTest.qWait(100);w.colors['Trabajo']='#ee4f9b'
ok('segundo grupo',T[4].group==T[5].group=='Trabajo',tabs(w))
drag(w,'Trabajo','Mi casa',.3);ok('grupo entero delante',w.groups()==['Trabajo','Mi casa'],tabs(w));foto(w,'6-grupos')
QTest.mouseClick(w.rail,L,NO,pt(w,'Mi casa'));QTest.qWait(100);ok('plegado','Mi casa' in w.rail.shut);foto(w,'7-plegado')
drag(w,T[1],'Mi casa',.6);ok('entra en plegado',T[1].group=='Mi casa',tabs(w))
w.flip_side();foto(w,'8-contraida-grupos');w.flip_side()
QTest.mouseDClick(w.rail,L,NO,pt(w,'Trabajo'));QTest.qWait(80);ok('doble clic renombra',w.rail.edit is not None and 'Trabajo' not in w.rail.shut);w.rail.stop_edit()
N.motor.configure(juntar=True,por='web');w.sort();ok('los tuyos no se tocan',T[4].group=='Trabajo' and T[0].group=='Mi casa',tabs(w))
rows=json.loads(json.dumps(sh.state()));sh.restore(rows);v=sh.windows[-1];QTest.qWait(500);ok('se recuerda',tabs(v)==tabs(w) and v.hue('Trabajo')=='#ee4f9b' and v.rail.shut==w.rail.shut,tabs(v),v.rail.shut)
from PyQt6.QtWidgets import QMenu
from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QContextMenuEvent
def mira():
    m=QApplication.activePopupWidget()
    if m:print('menu',[a.text() for a in m.actions()]);m.grab().save(O+'/9-menu.png');m.close()
for x in ('Trabajo',T[4]):
    QTimer.singleShot(400,mira);p=pt(w,x);QApplication.sendEvent(w.rail,QContextMenuEvent(QContextMenuEvent.Reason.Mouse,p,w.rail.mapToGlobal(p)))
QTimer.singleShot(400,mira);w.more()
w.close_tab(T[4]);w.close_tab(T[5]);QTest.qWait(200);ok('cerrar grupo entero','Trabajo' not in w.groups())
print('errores',len(bad));sys.stdout.flush();os._exit(0)
