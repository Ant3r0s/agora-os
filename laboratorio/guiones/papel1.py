import os,sys,time,subprocess
from pathlib import Path
H=Path.home();A=H/'.local/share/nimbo-centro'
c=H/'.config/Ágora/Apariencia.conf';c.parent.mkdir(parents=True,exist_ok=True);c.write_text('[General]\nhora_vidrio=dia\n')
subprocess.run(['magick','-size','800x500','gradient:orange-teal','/tmp/foto.png'])
def shot(n):subprocess.run(['spectacle','-b','-n','-f','-o',f'/tmp/fotos/{n}.png'],capture_output=True,timeout=9);time.sleep(.6)
code='''
import sys;sys.argv=[%r,%r];sys.path.insert(0,%r)
import casa,%s as M;from PyQt6.QtCore import QTimer
P=M.Programa;old=P.open
def op(self,what=()):
    old(self,what);w=self.windows[0]
    def go():
        w.paper();import imprimir
        s=next(x for x in w.findChildren(imprimir.Hoja));QTimer.singleShot(2600,lambda:(s.many.setValue(2),s.which.setText('1') if %r=='editor' else None,s.go()));QTimer.singleShot(5000,lambda:print('aviso',w.aviso.text.text(),flush=True))
    QTimer.singleShot(2500,go)
P.open=op;casa.start(P)'''
(H/'nota.txt').write_text('Lista de la compra\\npan, café, limones\\n')
for m,f in (('visor','/tmp/foto.png'),('editor',str(H/'nota.txt'))):
    p=subprocess.Popen(['python3','-c',code%(m+'.py',f,str(A),m,m)],cwd=str(A),stdout=open(f'/tmp/fotos/{m}.log','w'),stderr=subprocess.STDOUT);time.sleep(5.6);shot(m);time.sleep(4.5);p.terminate();print(m,open(f'/tmp/fotos/{m}.log').read()[-900:])
print(open('/tmp/fotos/lp.txt').read() if os.path.exists('/tmp/fotos/lp.txt') else 'sin lp');print('restos',[x for x in os.listdir('/run/user/1000') if x.startswith('nimbo-') and x.endswith('.txt')])
