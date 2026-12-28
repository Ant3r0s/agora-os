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
app=QApplication(['n']);app.setApplicationName('Navegador');app.setDesktopFileName(N.APP);app.setQuitOnLastWindowClosed(False);QIcon.setThemeName('ÁgoraGlass');N.vitral.choose(os.environ.get('HORA') or 'noche');N.vitral.install(app)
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
w=sh.open(['http://www.amazon.es/a','http://github.com/uno','http://tienda.es/silla','http://gitlab.com/dos','http://www.amazon.es/b','http://es.wikipedia.org/x']);w.resize(1240,740)
print('grupos',wait(lambda:w.groups()==['Compras','Código']),[(t.group,t.url[7:22]) for t in w.tabs]);wait(lambda:all(t.load==100 for t in w.tabs))
QTest.qWait(400);w.grab().save('/tmp/fotos/1-grupos.png')
tn=next(t for t in w.tabs if 'tienda' in t.url);w.go(tn);print('cortado',js(tn,'String(window.colado)'),tn.caught,'hueco escondido',wait(lambda:js(tn,'document.querySelector(".publi-caja").offsetHeight')==0),any('malo' in h for h in hits))
w.rail.fold('Compras');print('plegado',sum(not isinstance(x,str) for _,x in w.rail.lay()));w.rail.fold('Compras');w.regroup_tab(tn,'Compras');print('a mano',[t.group for t in w.tabs].count('Compras'),sh.state()[0]['tabs'][[t.url for t in w.tabs].index(tn.url)])
rows=dict(w.group_rows('Código'));rows['Guardar como mesa']();import nimbo_mesas as Me;m=Me.load()[0];print('mesa',m['nombre'],len(m['ventanas'][0]['dentro']['tabs']))
gh=next(t for t in w.tabs if 'github' in t.url);print('duerme',gh.doze())
rows['Preguntar a todas…']();q=w.findChild(X.Varias);q.line.setText('¿En qué se parecen?');q.grab().save('/tmp/fotos/2-varias.png');q.ask();print('pregunta',wait(lambda:any(a[0]=='Contar' for a in told)));c=next(a for a in told if a[0]=='Contar')[1];print(c[:120].replace('\n','|'),c.count('caldera'),len(c),'vuelve a dormir',gh.asleep())
w.go(tn);g=X.Vigilancias(w);print('precio',wait(lambda:g.b_price.isVisible() or not g.b_price.isHidden()),g.b_price.text());g.put('precio');g.grab().save('/tmp/fotos/3-vigila.png');g.pick();QTest.qWait(400)
r=js(tn,'JSON.stringify(document.querySelector("#stock").getBoundingClientRect())');r=json.loads(r);v=tn.view.focusProxy();w.grab();QTest.mouseMove(v,QPoint(int(r['x']+10),int(r['y']+6)));QTest.qWait(80);QTest.mouseClick(v,Qt.MouseButton.LeftButton,pos=QPoint(int(r['x']+10),int(r['y']+6)));print('trozo',wait(lambda:len(V.load())==2),[(x['que'],x['valor'],x['trozo']) for x in V.load()],w.band_text.text())
price[0]='39,90 €';V.write([{**x,'at':0} for x in V.load()]);fin=[];sh.vigia.run(None,lambda:fin.append(1));print('mira',wait(lambda:fin,14),[(x['dice'],x['fallos']) for x in V.load()])
w.new_tab('http://github.com/video');vt=w.tab;wait(lambda:vt.load==100);QTest.qWait(500);X.float_video(w,vt);print('flota',wait(lambda:vt.floating),bool(vt.floating.layer),w.front.isVisible(),w.front.say.text()[:28],js(vt,'JSON.stringify([innerWidth,v.offsetWidth,getComputedStyle(c).visibility])'));vt.floating.grab();QTest.qWait(300);vt.floating.grab().save('/tmp/fotos/4-flota.png');w.go(tn);print('sigue flotando',bool(vt.floating),vt.view.isVisible());X.land(vt,True);print('vuelve',w.tab is vt,vt.view.isVisible(),js(vt,'JSON.stringify([v.offsetWidth,!!document.getElementById("agora-solo")])'))
w.go(tn);k=X.Convertir(w);k.line.setText('Mi tienda');k.make();i=next(iter(X.webs()));print('web',i,(X.APPS/f'{i}.desktop').read_text().split('\n')[2:5],told[-1]);sh.web(i);a=sh.windows[-1];wait(lambda:a.tab.load==100);print('ventana',a.windowTitle(),a.side.isVisible(),a.b_star.isVisible(),app.desktopFileName());QTest.qWait(300);a.grab().save('/tmp/fotos/5-web.png');sh.web(i);print('una sola',len(sh.windows));a.close();print('no cuenta',len(sh.windows),len(sh.state()))
e=Path('/tmp/ex');e.mkdir();(e/'manifest.json').write_text('{"manifest_version":3,"name":"Prueba","version":"1.0","permissions":["storage"],"content_scripts":[{"matches":["*://*/*"],"js":["c.js"]}]}');(e/'c.js').write_text('document.documentElement.dataset.ext="si"')
with zipfile.ZipFile('/tmp/e.zip','w') as z:[z.write(f,f.name) for f in e.iterdir()]
(Path('/tmp/e.crx')).write_bytes(b'Cr24\3\0\0\0\4\0\0\0abcd'+Path('/tmp/e.zip').read_bytes());import archivos;archivos.ask=lambda *a,**k:print('PIDE',a[2]) or 'si'
x=N.Extensiones(w);x.put('/tmp/e.crx');wait(lambda:x.info() and x.info().isEnabled());x.grab().save('/tmp/fotos/6-ext.png');w.new_tab('http://es.wikipedia.org/ext');wait(lambda:w.tab.load==100);w.reload();QTest.qWait(1500);print('extensión',js(w.tab,'document.documentElement.dataset.ext'));x.flip();x.flip();QTest.qWait(300);r=N.extra_rows();sh.load_extensions();print('seguro',[v['probando'] for v in N.extra_rows().values()]);sh.load_extensions();print('tras caída',[v['on'] for v in N.extra_rows().values()]);x.drop();print('quitada',N.extra_rows(),list(S_.EXT.iterdir()));x.put('/tmp/ex/c.js');print(x.fact.text());x.close()
st=json.dumps(sh.state());w.close();QTest.qWait(200);print('guardado',len(N.motor.session()[0]['tabs']));n=sh.main();print('vuelve',len(n.tabs),n.groups())
print('errores',len(bad));sys.stdout.flush();os._exit(0)
