"""Archivos de verdad: el menú «Convertir a», convertir, ver el aviso y deshacer. Y Ajustes, Pantallas, con dos brillos."""
src=open('/tmp/caja/arch.py').read().split('\ndef go():')[0];exec(src)
from PyQt6.QtWidgets import QMenu
from PyQt6.QtCore import QPoint
for f in ('raro.xyz','cancion.mp3','web.html','copia.zip','carta.docx'):(D/f).unlink(missing_ok=True)
subprocess.run(['ffmpeg','-loglevel','error','-f','lavfi','-i','testsrc=duration=60:size=1280x720:rate=25','-preset','ultrafast',str(D/'Vídeo del bar.mp4')]);(D/'Carta.txt').write_text('Año nuevo en Ágora')
F=[str(D/f'Foto del viaje número {k}.png') for k in (1,2)]
def choices(paths,pic=''):
    got=[]
    def pop(m,at):
        a=next((a for a in m.actions() if a.text()=='Convertir a'),None);got.extend([x.text() for x in a.menu().actions()] if a else ['no se ofrece'])
        if a and pic:
            for n,q in (('a',m),('b',a.menu())):q.ensurePolished();q.adjustSize();q.grab().save(f'/tmp/fotos/menu-{n}.png')
    w.pop=pop;w.view.pick(paths);W(400);w.menu(QPoint(300,200));return got
def until(fn,n=30):
    t=time.time()
    while time.time()-t<n and not fn():W(100)
    W(500);return fn()
def go():
    try:
        W(1500)
        print('dos fotos',choices(F,True));print('vídeo',choices([str(D/'Vídeo del bar.mp4')]));print('carta',choices([str(D/'Carta.txt')]));print('carpeta',choices([str(D/'Facturas')]));print('mezcla',choices([F[0],str(D/'Carta.txt')]))
    except Exception:oops(*sys.exc_info())
    print('errores',len(bad),flush=True);os._exit(0)
QTimer.singleShot(300,go);app.exec()
