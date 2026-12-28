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
def js(tab,c):
    o=[];tab.view.page().runJavaScript(c,1,o.append);wait(lambda:o,4);return o[0] if o else None
wait(lambda:S_.rules.count==2)
def enciende(n):
    e=Path('/tmp/ex'+n);e.mkdir();(e/'manifest.json').write_text('{"manifest_version":3,"name":"Prueba","version":"1.0","permissions":["storage"],"content_scripts":[{"matches":["*://*/*"],"js":["c.js"]}]}');(e/'c.js').write_text('document.documentElement.dataset.ext="si"')
    box,card=S_.unpack('/tmp/ex'+n);N.extra_write({str(box):{'nombre':'Prueba','version':'1','puede':[],'on':True}});m=sh.profile.extensionManager();m.loadExtension(str(box));print('intento',n);QTest.qWait(900);print('bien',n,[x.isEnabled() for x in m.extensions() if x.name()=='Prueba'])
P=os.environ['P']
if P=='nada':enciende('0')
if P=='abierta':w=sh.open(['http://github.com/uno']);QTest.qWait(1500);enciende('1')
if P=='video':w=sh.open(['http://github.com/video']);QTest.qWait(1500);X.float_video(w,w.tab);QTest.qWait(800);X.land(w.tab);enciende('2')
if P=='web':
    w=sh.open(['http://github.com/uno']);QTest.qWait(1000);i=X.make_web('a','http://tienda.es/',w.tab.icon);sh.web(i);QTest.qWait(1200);sh.windows[-1].close();QTest.qWait(500);enciende('3')
if P=='vigia':w=sh.open(['http://github.com/uno']);QTest.qWait(800);V.add('http://tienda.es/','x','precio','1 EUR');sh.vigia.run(V.load());QTest.qWait(6000);enciende('4')
if P=='varias':w=sh.open(['http://a%d.es/'%k for k in range(6)]);QTest.qWait(2500);enciende('5')
print('fin bien');sys.stdout.flush();os._exit(0)