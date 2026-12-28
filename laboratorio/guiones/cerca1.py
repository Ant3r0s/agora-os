import sys,os;sys.path[:0]=['/tmp/caja',os.path.expanduser('~/.local/share/nimbo-centro'),os.path.expanduser('~/.local/share/taller')]
sys.argv=['cerca.py']
import casa,cerca,cerca_motor as m,threading,time,tempfile
from pathlib import Path
from PyQt6.QtCore import QTimer
from PyQt6.QtTest import QTest
H=Path.home();(H/'Documentos').mkdir(exist_ok=True);(H/'Descargas').mkdir(exist_ok=True)
for f in (H/'Descargas').glob('*'):f.unlink() if f.is_file() else None
big=H/'Documentos/boda.mp4';big.write_bytes(os.urandom(1<<20)*60)
import shutil;shutil.rmtree(m.CONF,ignore_errors=True)
OTRO=Path(tempfile.mkdtemp())
def script():
    app=casa.QApplication.instance();w=app.shell.windows[0]
    def grab(n):w.grab().save(f'/tmp/fotos/{n}.png');print('foto',n,flush=True)
    try:
        w.wall.show();w.order='x';w.resize(780,640);QTest.qWait(900);grab('1-vacia')
        conf=m.CONF;m.CONF=OTRO/'c';said=[]
        l=m.Puesto.listen;m.Puesto.listen=lambda s:None
        b=m.Puesto(lambda q,d:(said.append(q),q=='pide' and threading.Timer(1.2,lambda:b.reply(True)).start()),0,OTRO);b.open();b.port=b.web.server_address[1];m.Puesto.listen=l;m.CONF=conf
        w.post.met({'alias':'Móvil de Ana','deviceModel':'Pixel','deviceType':'mobile','fingerprint':b.print_,'port':b.port},'127.0.0.1')
        for n,k in (('Portátil del salón','desktop'),('iPhone','mobile')):w.post.met({'alias':n,'deviceType':k,'fingerprint':n.replace(' ','')},'192.168.1.9')
        QTest.qWait(300);w.take([str(big),str(H/'Documentos')]);w.take([str(big)]);grab('2-gente')
        who=next(p for p in w.post.seen() if p['nombre']=='Móvil de Ana');w.send(who);QTest.qWait(700);grab('3-esperando')
        t=time.time();n=0
        while w.busy and time.time()-t<20:
            QTest.qWait(40);n+=1
            if w.bar.part>.3 and n>0:grab('4-mandando');n=-9999
        print('mandado',(OTRO/'boda.mp4').stat().st_size==big.stat().st_size,round(time.time()-t,1),'s',w.aviso.text.text())
        me={'nombre':'Ágora','ip':'127.0.0.1','puerto':m.PORT,'https':True,'huella':w.post.print_};res=[]
        threading.Thread(target=lambda:res.append(b.send(me,[OTRO/'boda.mp4'])),daemon=True).start();QTest.qWait(800);grab('5-piden');w.yes();t=time.time()
        while not res and time.time()-t<20:QTest.qWait(50)
        QTest.qWait(200);grab('6-llegado');print('recibido',res,[p.name for p in (H/'Descargas').iterdir()])
        threading.Thread(target=lambda:res.append(b.send(me,[],'https://ejemplo.es una nota')),daemon=True).start();QTest.qWait(600);grab('7-texto');w.no();QTest.qWait(300)
        w.resize(430,640);QTest.qWait(300);grab('8-estrecha')
        w.close();QTest.qWait(300)
        import socket;s=socket.socket();print('cerrada: puerto',s.connect_ex(('127.0.0.1',m.PORT))!=0)
    except Exception:
        import traceback;traceback.print_exc()
    os._exit(0)
real=cerca.Programa.__init__
def init(s,a):real(s,a);QTimer.singleShot(1500,script)
cerca.Programa.__init__=init
casa.start(cerca.Programa)
