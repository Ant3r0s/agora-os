import sys,os,time,threading,http.server,json,shutil
from pathlib import Path
H=Path.home();B=H/'.local/share/nimbo-centro';sys.path[:0]=[str(B),str(H/'.local/share/taller')]
os.environ['QTWEBENGINE_DISABLE_SANDBOX']='1'
import faulthandler;faulthandler.enable()
for d in (H/'.local/state/nimbo/navegador',H/'.local/share/nimbo-navegador',H/'.config/nimbo/navegador.json'):shutil.rmtree(d,ignore_errors=True) if d.is_dir() else d.unlink(missing_ok=True)
(H/'Descargas').mkdir(exist_ok=True)
for f in (H/'Descargas').glob('*'):f.unlink()
TXT='<p>'+'La caldera vuelve a fallar y nadie sabe por qué. '*14+'</p>'
PG={'/':'<title>El Diario de Prueba</title><meta name=viewport content="width=device-width"><style>body{font:18px sans-serif;max-width:760px;margin:40px auto}nav{background:#eee}</style><nav class=menu>Menú ruido</nav><article><h1>La caldera de la ciudad</h1>'+TXT*3+'<a id=n target=_blank href=/dos>Abrir la dos</a> <a id=d href=/bajar>Bajar</a></article><script src="http://doubleclick.net/x.js"></script>',
'/dos':'<title>Página dos</title><body style="background:#123;color:#fff;font:30px sans-serif">Dos<input id=i>','/cam':'<title>Cámara</title><button>cam</button><script>navigator.geolocation.getCurrentPosition(()=>document.title="SI",e=>document.title="NO "+e.code)</script>'}
class S(http.server.BaseHTTPRequestHandler):
    def log_message(s,*a):pass
    def do_GET(s):
        p=s.path.split('?')[0]
        if p=='/bajar':
            s.send_response(200);s.send_header('Content-Disposition','attachment; filename="../factura.pdf"');s.send_header('Content-Length','50000');s.end_headers();s.wfile.write(b'x'*50000);return
        t=PG.get(p);s.send_response(200 if t else 404);s.send_header('Content-Type','text/html; charset=utf-8');s.end_headers();s.wfile.write((t or 'no').encode())
srv=http.server.ThreadingHTTPServer(('127.0.0.1',8000),S);threading.Thread(target=srv.serve_forever,daemon=True).start()
import navegador as N
from PyQt6.QtTest import QTest
from PyQt6.QtCore import Qt,QUrl
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication
bad=[]
def oops(*a):
    import traceback;print('ERROR');traceback.print_exception(*a);bad.append(1);sys.stdout.flush()
sys.excepthook=oops
QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
app=QApplication(['n']);app.setDesktopFileName(N.APP);app.setQuitOnLastWindowClosed(False)
QIcon.setThemeSearchPaths([str(H/'.local/share/icons'),'/usr/share/icons']);QIcon.setThemeName('ÁgoraGlass')
N.vitral.choose(os.environ.get('HORA') or 'noche');N.vitral.install(app)
sh=N.Programa(app);U='http://localhost:8000'
def wait(fn,n=12):
    t=time.time()
    while time.time()-t<n:
        QTest.qWait(80)
        try:
            if fn():return True
        except Exception:pass
    print('  no llega',flush=True);return False
def pic(n):QTest.qWait(350);w.grab().save(f'/tmp/fotos/{n}.png')
w=sh.open([]);w.resize(1240,740);QTest.qWait(600);pic('1-portada')
QTest.keyClicks(w.place,'localhost:8000');pic('2-escribe');QTest.keyClick(w.place,Qt.Key.Key_Return)
print('carga',wait(lambda:w.tab.title=='El Diario de Prueba' and w.tab.load==100),w.tab.title,w.place.text(),'parados',w.tab.caught,flush=True);pic('3-pagina')
w.tab.view.page().runJavaScript('document.getElementById("n").click()');print('ventana nueva->pestaña',wait(lambda:len(w.tabs)==2),flush=True)
print('título dos',wait(lambda:w.tabs[1].title=='Página dos'),[t.title for t in w.tabs])
w.go(w.tabs[0]);w.pair(w.tabs[1]);QTest.qWait(600);print('juntas',len(w.shown),[t.view.isVisible() for t in w.tabs],[t.view.width() for t in w.tabs]);pic('4-juntas')
w.shown=[w.tab];w.go(w.tabs[0]);w.read();print('leer',wait(lambda:w.tab.read));print('ruido fuera','Menú' not in w.tab.read.toPlainText());pic('5-leer');w.read()
w.star();print('guardada',N.motor.marks())
w.tab.view.page().runJavaScript('document.getElementById("d").click()');print('baja',wait(lambda:(H/'Descargas/factura.pdf').exists() and sh.downs and sh.downs[0].isFinished()),os.listdir(H/'Descargas'));pic('6-descarga');w.downs.hide()
w.to(U+'/cam');print('pide cámara',wait(lambda:w.band.isVisible()),w.band_text.text());pic('7-permiso')
from PyQt6.QtWidgets import QPushButton
b=[x for x in w.band.findChildren(QPushButton) if x.text()=='No'];b and b[0].click();print('negada',wait(lambda:w.tab.title.startswith('NO')),w.tab.title)
w.begin_find();w.seek_text.setText('cam');QTest.qWait(500);print('buscar',w.seek_count.text());w.end_find()
w.back();wait(lambda:w.tab.title=='El Diario de Prueba')
w.tabs[1].view.page().runJavaScript('1');print('duerme',w.tabs[1].doze(),w.tabs[1].asleep());w.go(w.tabs[1]);print('despierta',wait(lambda:not w.tabs[1].asleep() and w.tabs[1].load==100))
w.pdf();print('pdf',wait(lambda:any('dos' in f for f in os.listdir(H/'Descargas'))),os.listdir(H/'Descargas'))
QTest.qWait(400)
from PyQt6.QtWebEngineCore import QWebEnginePage
w.to('chrome://crash');print('caída',wait(lambda:'caído' in w.band_text.text() and w.band.isVisible()),w.band_text.text());w.to(U+'/dos');wait(lambda:w.tab.title=='Página dos' and w.tab.load==100)
sh.save();st=N.motor.session();print('sesión',st)
v=sh.open([U+'/dos'],True);wait(lambda:v.tab.title=='Página dos');n=len(N.motor.past());QTest.qWait(300);print('privada no apunta',n==len(N.motor.past()),'ni sale en estado',len(sh.state())==1);v.grab().save('/tmp/fotos/8-privada.png');v.close();QTest.qWait(1800)
print('historial',[(r[0],r[1]) for r in N.motor.past()])
w.history();pic('9-historial');[h.close() for h in w.findChildren(N.Historial)]
w.new_tab();pic('b-portada');w.close_tab(w.tab);w.resize(540,700);pic('a-estrecho');w.resize(1240,740)
sh.restore(st);z=sh.windows[-1];QTest.qWait(1200);print('vuelve',[(t.title,t.view is not None) for t in z.tabs]);z.close();QTest.qWait(300)
N.QTimer.singleShot(0,lambda:None)
kids=os.popen("ps -eo rss,args | grep -c '[Q]tWebEngineProcess'").read().strip();print('procesos web',kids)
def cpu():return sum(int(open(f'/proc/{p}/stat').read().rsplit(')',1)[1].split()[k]) for p in os.listdir('/proc') if p.isdigit() for k in(11,12) if 'WebEngine' in open(f'/proc/{p}/cmdline').read() or int(p)==os.getpid())
a=cpu();QTest.qWait(4000);print('CPU reposo',(cpu()-a)/100,'s en 4')
print('errores',len(bad),flush=True);os._exit(0)
