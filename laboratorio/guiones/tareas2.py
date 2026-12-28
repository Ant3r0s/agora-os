"""Progreso: un programa de KDE inventado, uno de Ubuntu, uno de Ágora y una cuenta atrás; con la mano encima, parar y pausar; y kioclient de verdad."""
import os,sys,time,json,subprocess
from pathlib import Path
H=Path.home();A=H/'.local/share/nimbo-centro';sys.path[:0]=['/tmp/caja',str(A),str(H/'.local/share/taller')]
(H/'.config/nimbo').mkdir(parents=True,exist_ok=True);(H/'.config/nimbo/sin-plasma').touch();(H/'.config/nimbo/reloj.json').unlink(missing_ok=True)
c=H/'.config/Ágora/Apariencia.conf';c.parent.mkdir(parents=True,exist_ok=True);c.write_text('[General]\nhora_vidrio=%s\n'%(os.environ.get('HORA') or 'noche'))
def shot(n):subprocess.run(['spectacle','-b','-n','-f','-o',f'/tmp/fotos/{n}.png'],capture_output=True,timeout=9);time.sleep(.3)
p=subprocess.Popen(['python3',str(A/'isla.py')],stdout=open('/tmp/fotos/isla.log','w'),stderr=subprocess.STDOUT,env={**os.environ,'GDK_BACKEND':'wayland'});time.sleep(4)

mon=subprocess.Popen(['dbus-monitor','--session',"path='/JobViewServer'","interface='org.kde.JobViewV3'"],stdout=open('/tmp/fotos/bus.txt','w'))
srv=subprocess.Popen(['python3','-c',"""
import http.server,time
class S(http.server.BaseHTTPRequestHandler):
    def do_HEAD(s):s.send_response(200);s.send_header('Content-Length','30000000');s.end_headers()
    def do_GET(s):
        s.do_HEAD()
        for _ in range(100):s.wfile.write(b'0'*300000);s.wfile.flush();time.sleep(.08)
    def log_message(s,*a):pass
http.server.ThreadingHTTPServer(('127.0.0.1',8099),S).serve_forever()"""]);time.sleep(1)
k=subprocess.Popen(['kioprueba','http://127.0.0.1:8099/pelicula.mkv',str(H/'peli.mkv')],stdout=open('/tmp/fotos/kio.txt','w'),stderr=subprocess.STDOUT)
def q():return subprocess.run(['busctl','--user','call','org.nimbo.Isla','/Isla','org.nimbo.Isla','EnMarcha'],capture_output=True,text=True).stdout.strip()
for n in range(9):
    time.sleep(.8);print(q(),k.poll())
    if n==4:
        shot('kio')
        from raton import Raton
        r=Raton();w=lambda ms:time.sleep(ms/1000);r.go(683,20,w);time.sleep(.8);shot('kio_lista');r.go(683+190-31,14+7+31,w);time.sleep(.2);r.click()
print('tras parar',k.poll(),(H/'peli.mkv').exists(),q());srv.terminate();print(open('/tmp/fotos/kio.txt').read()[-400:]);print(p.poll())
