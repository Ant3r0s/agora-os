import base,os,sys,time,threading,http.server,json,subprocess
from pathlib import Path
from PyQt6.QtTest import QTest
from PyQt6.QtGui import QIcon,QPixmap,QColor
sys.path.insert(0,'/tmp/caja');import foto
os.environ['QTWEBENGINE_DISABLE_SANDBOX']='1'
class S(http.server.BaseHTTPRequestHandler):
    def log_message(s,*a):pass
    def do_GET(s):
        s.send_response(200);s.send_header('Content-Type','text/html; charset=utf-8');s.end_headers()
        s.wfile.write(b'<title>WhatsApp</title><body style="background:#0b6"><h1>Chats</h1><script>setInterval(()=>fetch("/n").then(r=>r.text()).then(t=>{const n=t.match(/<i>(.*)<.i>/);document.title=n?n[1]:"WhatsApp"}),300)</script>' if s.path!='/n' else ('<i>'+tit[0]+'</i>').encode())
tit=['WhatsApp'];srv=http.server.ThreadingHTTPServer(('127.0.0.1',8000),S);threading.Thread(target=srv.serve_forever,daemon=True).start()
def bg(fn):
    t=threading.Thread(target=fn);t.start()
    while t.is_alive():QTest.qWait(5)
def ok(n,c,*x):print('OK ' if c else 'MAL',n,*x,flush=True)
def til(f,n=12):
    t=time.time()
    while time.time()-t<n:
        QTest.qWait(60)
        if f():return True
    return False
def va(h):
    import navegador_extra as X
    T=QTest.qWait;w=h.windows[0];w.page('workspace');pm=QPixmap(64,64);pm.fill(QColor('#1fbf83'))
    i=X.make_web('WhatsApp','http://127.0.0.1:8000/',QIcon(pm));w.pin(i,True);T(400);w.open_pin(i)
    c=h.native.clients;ok('se abre con su nombre',til(lambda:any(m.get('app')==i for m in c.values()),15),[(m.get('app'),m.get('title')) for m in c.values()])
    T(1500);k=next(iter(c));d=w.dock;it=lambda:next(x for x in d.items if x and x[0]=='ancla:'+i)
    ok('punto abierta',it()[6]=='abierta',[x[0] for x in d.items if x and x[0].startswith('app:')])
    h.native.minimize(k);T(1200);ok('punto minimizada',it()[6]=='baja');ok('no bota sola',not d.call.isActive());bg(lambda:foto.shot('1-min',w.output_name))
    calls=[];r=d.ring;d.ring=lambda a:(calls.append(a),r(a))
    tit[0]='(1) WhatsApp';ok('llega aviso y bota',til(lambda:d.hops,6),calls,d.hoppers);T(1500);n=len(calls)
    for x in ('Ana te escribe','(1) WhatsApp')*2:tit[0]=x;T(500)
    ok('titulo que alterna no repite',len(calls)==n,len(calls));tit[0]='(2) WhatsApp';ok('otro mensaje',til(lambda:len(calls)>n,4))
    T(1200);it()[4]();T(1500);ok('clic la trae',it()[6]=='abierta' and not c[k].get('low'));bg(lambda:foto.shot('2-vuelve',w.output_name))
    m=len(calls);tit[0]='(3) WhatsApp';T(1500);ok('delante no bota',len(calls)>m and not d.hops)
    h.native.minimize(k);T(1000);subprocess.Popen(['python3',str(Path.home()/'.local/share/nimbo-centro/navegador.py'),'--web='+i]);ok('lanzarla otra vez la trae',til(lambda:not c[k].get('low'),8),len(c))
    return 50
base.go([('',va)])
