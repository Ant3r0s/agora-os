import sys,os,time
from pathlib import Path
H=Path.home();B=H/'.local/share/nimbo-centro';sys.path[:0]=[str(B),str(H/'.local/share/taller')]
import faulthandler;faulthandler.enable()
import shutil,subprocess
D=H/'Documentos'
for d in (D,H/'Descargas',H/'Imágenes',H/'Escritorio',H/'.local/state/nimbo/marea',H/'.local/share/Trash',H/'.local/state/nimbo/archivos'):shutil.rmtree(d,ignore_errors=True)
for d in (D,H/'Descargas',H/'Imágenes',H/'Escritorio'):d.mkdir(parents=True)
(H/'.config').mkdir(exist_ok=True);(H/'.config/user-dirs.dirs').write_text('\n'.join(f'XDG_{a}_DIR="$HOME/{b}"' for a,b in (('DESKTOP','Escritorio'),('DOWNLOAD','Descargas'),('DOCUMENTS','Documentos'),('PICTURES','Imágenes'))))
(H/'.config/nimbo').mkdir(exist_ok=True);(H/'.config/nimbo/marea.json').unlink(missing_ok=True)
from PyQt6.QtGui import QImage,QColor,QPainter
from PyQt6.QtWidgets import QApplication
from PyQt6.QtTest import QTest
from PyQt6.QtCore import Qt,QTimer
import archivos as A, nimbo_marea as M, archivos_motor as Mo
app=QApplication(['a']);app.setDesktopFileName(A.APP);app.setQuitOnLastWindowClosed(False)
bad=[]
def oops(*a):
    import traceback;print('ERROR');traceback.print_exception(*a);bad.append(1);sys.stdout.flush()
sys.excepthook=oops
A.vitral.choose(os.environ.get('HORA') or 'noche');A.vitral.install(app)
for i,c in enumerate(('#ee4f9b','#1fbf83','#f5b21d')):
    im=QImage(900,600,QImage.Format.Format_RGB32);im.fill(QColor(c));p=QPainter(im);p.setBrush(QColor('white'));p.drawEllipse(200+i*80,120,300,300);p.end();im.save(str(D/f'Foto del viaje número {i+1}.png'))
for n in ('Facturas','Proyecto del bar','Viaje'):(D/n).mkdir()
for k in range(12):(D/'Facturas'/f'Factura {k+1}.txt').write_text('Total 100 euros telefonía')
for n in ('Informe de gastos.md','Presupuesto 2026.xlsx','Contrato de alquiler firmado definitivo.pdf','cancion.mp3','web.html','copia.zip','carta.docx','raro.xyz'):(D/n).write_text('hola '+n+'\n'*3+'<b>zapato</b>')
T=time.time()
for k in range(20,0,-3):
    (D/f'Notas {k}.txt').write_text('v'*k)
    if k==8:(D/'web.html').write_text('otra cosa')
    if k==5:(D/'Viaje').rmdir();(D/'Notas 14.txt').unlink()
    M.scan(T-k*86400)
S=A.Programa(app);w=S.open(str(D));w.resize(int(os.environ['ANCHO'])-60,int(os.environ['ALTO'])-90)
W=QTest.qWait
def shot(n):w.grab().save(f'/tmp/fotos/{n}.png');print('ok',n,flush=True)
def names():return [r.name for r in w.view.model_.rows]
def go():
    try:
        W(1800);shot('1-vidrios');print(names())
        w.view.pick([str(D/'Foto del viaje número 1.png')]);W(500);shot('2-ficha')
        w.shape(False);W(400);shot('3-lista');w.look();W(700);shot('4-mirada');w.look_next(1);W(500);w.mirada.shut()
        w.b_time.click();W(500);w.tide.put(T-10*86400,True);W(700);shot('5-tiempo');print('entonces',names())
        w.view.pick([str(D/'Notas 14.txt')]);w.bring();W(700);print('traido',(D/'Notas 14.txt').exists());w.tide.put(time.time(),True);W(400);w.b_time.click()
        w.shape(True);w.find.setText('telefonia');w.search();W(1500);print('busca telefonia',names());w.find.setText('telefonía');w.search();W(1800);shot('6-busca');print('busca telefonía',len(names()));w.find.clear();W(500)
        w.view.pick([str(D/'raro.xyz')]);w.copy(True);w.go(str(D/'Facturas'));W(500);w.paste();W(700);print('movido',(D/'Facturas/raro.xyz').exists(),not (D/'raro.xyz').exists());shot('7-pegado');w.undo();W(500);print('vuelto',(D/'raro.xyz').exists())
        from PyQt6.QtGui import QDropEvent;from PyQt6.QtCore import QPointF
        k=next(i for i,x in enumerate(w.view.model_.rows));w.up();W(500);j=next(i for i,x in enumerate(w.view.model_.rows) if x.name=='Proyecto del bar');at=QPointF(w.view.visualRect(w.view.model_.index(j)).center())
        pk=A.piezas.parcel([str(D/'carta.docx')]);ev=QDropEvent(at,Qt.DropAction.MoveAction|Qt.DropAction.CopyAction,pk,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier);w.view.dropEvent(ev);W(600);print('soltado',os.listdir(D/'Proyecto del bar'));w.undo();W(500)
        w.go(str(D/'Facturas'));W(400);w.up();W(500);print('elegida',[r.name for r in w.view.picked()])
        w.view.pick([str(D/'web.html')]);w.begin_rename();W(300);shot('8-nombre');e=w.view.findChild(A.QLineEdit,'nombre');print('sel',e.selectedText());e.setText('pagina.html');QTest.keyClick(e,Qt.Key.Key_Return);W(500);print('renombrado',(D/'pagina.html').exists(),[r.name for r in w.view.picked()])
        w.view.setFocus();QTest.keyClick(w.view,Qt.Key.Key_Delete);W(600);print('tirado',not (D/'pagina.html').exists());shot('9-aviso')
        w.go('papelera:');W(500);print('papelera',names());shot('a-papelera');w.view.selectAll();w.give_back();W(600);print('devuelto',(D/'pagina.html').exists())
        w.new_tab(str(H));W(500);shot('b-pestana');w.close_tab(1);W(300);w.go(str(D));W(400);w.new_folder();W(900);print('carpeta nueva',bool(w.view.findChild(A.QLineEdit,'nombre')));QTest.keyClick(w.view.findChild(A.QLineEdit,'nombre'),Qt.Key.Key_Escape);W(200)
        big=D/'grande.bin'
        with open(big,'wb') as f:f.truncate(3_000_000)
        w.go(str(D/'no/existe'));W(500);print('cercana',w.at)
        w.go('/root');W(400);print('sin permiso',w.nothing.text())
        r=subprocess.Popen(['gdbus','call','--session','--dest','org.freedesktop.FileManager1','--object-path','/org/freedesktop/FileManager1','--method','org.freedesktop.FileManager1.ShowItems',f"['file://{D}/cancion.mp3']",''],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True);W(1500);print('mostrar',r.communicate(timeout=2)[0].strip(),len(S.windows),[x.name for x in S.windows[-1].view.picked()])
        w.go(str(D));w.resize(500,420);W(500);shot('c-estrecho')
        import psutil;print('MB',psutil.Process().memory_info().rss//1000000)
        w.close();S.windows[-1].close();W(200);print('ventanas',len(S.windows),'siesta',S.nap.isActive())
    except Exception:oops(*sys.exc_info())
    print('errores',len(bad),flush=True);os._exit(0)
QTimer.singleShot(300,go);app.exec()
