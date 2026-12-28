"""Mensajes (móvil falso), Tipografía y Abrir con."""
import os,sys,time,subprocess
from pathlib import Path
H=Path.home();A=H/'.local/share/nimbo-centro';sys.path[:0]=['/tmp/caja',str(A),str(H/'.local/share/taller')]
c=H/'.config/Ágora/Apariencia.conf';c.parent.mkdir(parents=True,exist_ok=True);c.write_text('[General]\nhora_vidrio=%s\n'%(os.environ.get('HORA') or 'noche'))
card=H/'.local/share/kpeoplevcard/kdeconnect-abc/1.vcf';card.parent.mkdir(parents=True,exist_ok=True);card.write_text('BEGIN:VCARD\nFN:Lucía Prado\nTEL;CELL:600 111 222\nEND:VCARD\n')
fake=subprocess.Popen(['python3','/tmp/caja/movil_falso.py'],stdout=open('/tmp/fotos/movil.log','w'),stderr=subprocess.STDOUT);time.sleep(1)
def shot(n,wait=1.5):time.sleep(wait);subprocess.run(['spectacle','-b','-n','-f','-o',f'/tmp/fotos/{n}.png'],capture_output=True,timeout=9);time.sleep(.6)
what=os.environ.get('P')
if what=='sms':
    code='''
import sys;sys.argv=['mensajes.py'];sys.path.insert(0,%r)
import casa,mensajes;from PyQt6.QtCore import QTimer
P=mensajes.Programa;old=P.open
def op(self,what=()):
    w=old(self,what);print('abierta',flush=True)
    QTimer.singleShot(1500,lambda:print('filas',[r['titulo'] for r in w.list.rows.items],flush=True) or w.list.setCurrentIndex(w.list.rows.index(0)))
    QTimer.singleShot(4500,lambda:(w.line.setText('Voy saliendo'),w.send()));QTimer.singleShot(8500,lambda:print('hilo',[m['texto'] for m in w.messages[1].values()],flush=True));return w
P.open=op;casa.start(P)'''%str(A)
    p=subprocess.Popen(['python3','-c',code],cwd=str(A),stdout=open('/tmp/fotos/app.log','w'),stderr=subprocess.STDOUT);shot('sms-1',4.5);shot('sms-2',3.5);time.sleep(1.5)
else:
    import glob;f=next(x for x in glob.glob('/usr/share/fonts/**/*.ttf',recursive=True) if 'erif' in x)
    p=subprocess.Popen(['python3',str(A/'tipografia.py'),f],stdout=open('/tmp/fotos/app.log','w'),stderr=subprocess.STDOUT);shot('letra',4)
    r=subprocess.run(['python3','-c',f"import sys;sys.path.insert(0,{str(A)!r});import tipografia as t;p=t.install({f!r});print(p,t.there({f!r}))"],capture_output=True,text=True);print('instalar',r.stdout,r.stderr[-400:])
    p.terminate()
    g=subprocess.Popen(['python3',str(A/'elegir.py')],stdout=open('/tmp/fotos/elegir.log','w'),stderr=subprocess.STDOUT);time.sleep(3)
    q=subprocess.Popen(['gdbus','call','--session','--timeout','20','-d','org.freedesktop.impl.portal.desktop.nimbo','-o','/org/freedesktop/portal/desktop','-m','org.freedesktop.impl.portal.AppChooser.ChooseApplication','/a/b','x','','["org.gimp.GIMP","org.nimbo.Visor","com.google.Chrome"]','{"filename":<"foto de la playa.png">,"last_choice":<"org.nimbo.Visor">}'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    shot('conque',3)
    subprocess.run(['gdbus','call','--session','-d','org.freedesktop.impl.portal.desktop.nimbo','-o','/a/b','-m','org.freedesktop.impl.portal.Request.Close'],capture_output=True);print('cerrada por quien pregunta:',q.communicate(timeout=20)[0]);print(open('/tmp/fotos/elegir.log').read()[-600:])
print(open('/tmp/fotos/app.log').read()[-1500:]);print(open('/tmp/fotos/movil.log').read()[-900:])
