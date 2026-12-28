"""Archivos de verdad: el menú «Convertir a», convertir, ver el aviso y deshacer. Y Ajustes, Pantallas, con dos brillos."""
src=open('/tmp/caja/arch.py').read().split('\ndef go():')[0];exec(src)
from PyQt6.QtWidgets import QMenu
from PyQt6.QtCore import QPoint
for f in ('raro.xyz','cancion.mp3','web.html','copia.zip','carta.docx'):(D/f).unlink(missing_ok=True)
subprocess.run(['ffmpeg','-loglevel','error','-f','lavfi','-i','testsrc=duration=60:size=1280x720:rate=25','-preset','ultrafast',str(D/'Vídeo del bar.mp4')]);(D/'Carta.txt').write_text('Año nuevo en Ágora')
F=[str(D/f'Foto del viaje número {k}.png') for k in (1,2)]
def choices(paths,pic=''):
    got=[]
    def look():
        m=QApplication.activePopupWidget()
        if m is None:return got.append('sin menú')
        a=next((a for a in m.actions() if a.text()=='Convertir a'),None);got.extend([x.text() for x in a.menu().actions()] if a else ['no se ofrece'])
        if a and pic:a.menu().popup(m.mapToGlobal(QPoint(m.width(),m.actionGeometry(a).y())));W(500);a.menu().grab().save('/tmp/fotos/menu-b.png');m.grab().save('/tmp/fotos/menu-a.png');a.menu().close()
        m.close()
    w.view.pick(paths);W(400);QTimer.singleShot(500,look);w.menu(w.mapToGlobal(QPoint(300,200)));return got
def until(fn,n=30):
    t=time.time()
    while time.time()-t<n and not fn():W(100)
    W(500);return fn()
def go():
    try:
        W(1500)
        print('dos fotos',choices(F,True));print('vídeo',choices([str(D/'Vídeo del bar.mp4')]));print('carta',choices([str(D/'Carta.txt')]));print('carpeta',choices([str(D/'Facturas')]));print('mezcla',choices([F[0],str(D/'Carta.txt')]))
        w.convert(F,'pdf');print('pdf',until(lambda:(D/'Fotos.pdf').exists()),w.aviso.text.text());shot('conv-1');w.undo();W(900);print('deshecho',not (D/'Fotos.pdf').exists())
        w.convert([str(D/'Carta.txt')],'papel');W(1200);shot('conv-2');print('carta',until(lambda:(D/'Carta.pdf').exists()),w.aviso.text.text())
        w.convert([str(D/'Vídeo del bar.mp4')],'movil');W(2200);shot('conv-3');print('va por',w.aviso.text.text());w.aviso.act();print('parado',until(lambda:not w.aviso.work),w.aviso.text.text(),[p.name for p in D.iterdir() if 'deo' in p.name])
        (D/'Malo.pdf').write_text('no');w.convert([str(D/'Malo.pdf')],'texto');until(lambda:'Malo' in w.aviso.text.text());print('malo',w.aviso.text.text())
        import ajustes,luz,equipo_motor as e,ajustes_motor as m
        luz.screens=lambda:[{'id':'portatil','nombre':'El portátil','valor':80},{'id':'HDMI-A-1','nombre':'La pantalla de fuera','valor':55}];sent=[];luz.put=lambda i,v:(sent.append((i,v)),True)[1]
        m.screens=lambda:[];e.places=lambda:[];e.night=lambda:{'on':False,'calor':4500,'cuando':'sol','desde':'21:30','hasta':'07:00'}
        x=ajustes.Programa(app).open(['pantallas']);x.resize(1000,680);W(1500)
        from PyQt6.QtWidgets import QSlider,QCheckBox
        b=[s for s in x.findChildren(QSlider) if s.accessibleName()];print([s.accessibleName() for s in b]);b[1].setValue(33);W(900);print('mandado',sent)
        luz.save(noche=True);x.see_pantallas();W(900);x.grab().save('/tmp/fotos/ajustes.png')
    except Exception:oops(*sys.exc_info())
    print('errores',len(bad),flush=True);os._exit(0)
QTimer.singleShot(300,go);app.exec()
