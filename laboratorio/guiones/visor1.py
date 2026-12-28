import sys,os,time,json,subprocess
from pathlib import Path
H=Path.home();B=H/'.local/share/nimbo-centro';sys.path[:0]=[str(B),str(H/'.local/share/taller')]
import faulthandler;faulthandler.enable()
from PyQt6.QtTest import QTest
from PyQt6.QtCore import Qt,QPoint,QPointF,QRectF
from PyQt6.QtGui import QImage,QPainter,QColor,QFont,QIcon
from PyQt6.QtWidgets import QApplication,QInputDialog
bad=[]
def oops(*a):
    import traceback;print('ERROR');traceback.print_exception(*a);bad.append(1);sys.stdout.flush()
sys.excepthook=oops
import casa,visor as V,visor_pdf as P,visor_motor as M,vitral
app=QApplication(['v']);app.setDesktopFileName(V.APP);app.setQuitOnLastWindowClosed(False);QIcon.setThemeName('ÁgoraGlass')
vitral.choose(os.environ.get('HORA') or 'noche');vitral.install(app);casa.run=lambda a:print('LANZA',[str(x)[-40:] for x in a])
D=H/'visor';subprocess.run(['rm','-rf',str(D)]);D.mkdir()
im=QImage(900,500,QImage.Format.Format_RGB32);im.fill(QColor('#f4f7f8'));p=QPainter(im);f=QFont('Noto Sans');f.setPixelSize(44);p.setFont(f);p.drawText(60,120,'Factura de la caldera');p.drawText(60,210,'Total 182,40 euros');p.fillRect(600,300,200,120,QColor('#25c0c8'));p.end()
im.save(str(D/'foto 1.png'));im.save(str(D/'foto 2.jpg'));im.save(str(D/'foto 10.png'))
import cairo
def mk(path,n):
    s=cairo.PDFSurface(str(path),595,842);c=cairo.Context(s)
    for k in range(n):
        c.set_font_size(22);c.move_to(70,100);c.show_text(f'Contrato secreto {k+1}');c.set_font_size(12);c.move_to(70,140);c.show_text('La clave es calabaza azul y nadie lo sabe');c.show_page()
    s.finish()
mk(D/'uno.pdf',3);mk(D/'dos.pdf',2)
import docx,openpyxl
d=docx.Document();d.add_heading('Informe',1);d.add_paragraph('Hola con ').add_run('negrita').bold=True;t=d.add_table(2,2);t.cell(0,0).text='A';t.cell(1,1).text='Z';d.save(D/'carta.docx')
b=openpyxl.Workbook();ws=b.active;ws.append(['Mes','Euros']);[ws.append([m,v]) for m,v in(('Enero',120.5),('Febrero',90))];b.create_sheet('Otra').append(['x']);b.save(D/'cuentas.xlsx')
(D/'lista.csv').write_text('nombre;edad\nAna;33\nLuis;40\n')
(D/'raro[1].txt').write_text('corchete');(D/'sub').mkdir();(D/'sub/hondo.txt').write_text('hondo')
subprocess.run(['7z','a','-bd','paquete.zip','raro[1].txt','sub','foto 1.png'],cwd=D,capture_output=True);subprocess.run(['7z','a','-bd','paquete.7z','raro[1].txt','sub'],cwd=D,capture_output=True);subprocess.run(['tar','czf','paquete.tar.gz','raro[1].txt','sub'],cwd=D)
subprocess.run(['ffmpeg','-loglevel','error','-f','lavfi','-i','testsrc=size=640x360:rate=24:duration=6','-f','lavfi','-i','sine=frequency=440:duration=6','-pix_fmt','yuv420p','-shortest',str(D/'peli.mp4')])
def wait(fn,n=15):
    t=time.time()
    while time.time()-t<n:
        QTest.qWait(60)
        try:
            if fn():return True
        except Exception:pass
    print('  no llega',flush=True);return False
def pic(n):QTest.qWait(200);w.grab();QTest.qWait(300);w.grab().save(f'/tmp/fotos/{n}.png')
sh=V.Programa(app);w=sh.open([]);QTest.qWait(300);pic('0-vacio')
w.open_path(str(D/'foto 1.png'));v=w.view;print('foto',wait(lambda:not v.foto.image.isNull() and len(w.row)==3),w.more.text())
QTest.keyClick(w,Qt.Key.Key_Right);wait(lambda:'foto 2' in w.path and '2 de 3' in w.more.text());print('orden',[Path(r).name for r in w.row]);QTest.keyClick(w,Qt.Key.Key_Left);wait(lambda:'foto 1.' in w.path);QTest.qWait(300)
v.b_mark.click();fo=v.foto
def drag(tool,a,b):
    fo.set_tool(tool);box,s=fo.spot(),fo.scale();q=[QPoint(round(box.x()+x*s),round(box.y()+y*s)) for x,y in(a,b)];QTest.mousePress(fo,Qt.MouseButton.LeftButton,pos=q[0]);QTest.mouseMove(fo,(q[0]+q[1])/2);QTest.mouseMove(fo,q[1]);QTest.mouseRelease(fo,Qt.MouseButton.LeftButton,pos=q[1])
drag('flecha',(500,420),(600,350));drag('tapar',(50,165),(480,225));drag('marco',(50,70),(560,135));drag('fluor',(60,110),(500,110));drag('lapiz',(700,100),(800,200))
QInputDialog.getMultiLineText=staticmethod(lambda *a,**k:('Mira\nesto',True));drag('texto',(640,60),(640,60));drag('numero',(850,450),(850,450));pic('1-marcas');print('marcas',len(fo.marks),fo.flat().pixelColor(100,200).name())
v.save_copy();wait(lambda:'marcada' in w.path);QTest.qWait(400);print('copia',Path(w.path).name,v.dirty())
v.read();print('ocr',wait(lambda:'caldera' in QApplication.clipboard().text()),repr(QApplication.clipboard().text()),'182' in QApplication.clipboard().text());v.said.hide()
drag('recorte',(100,50),(500,300));pic('2-recorte');v.foto.cut();print('recortada',fo.image.width(),fo.image.height());v.replace();QTest.qWait(500);print('sustituida',QImage(w.path).size(),v.dirty());v.to_pdf();print('a pdf',[f.name for f in D.glob('*marcada*.pdf')])
w.open_path(str(D/'uno.pdf'));v=w.view;print('pdf',w.more.text(),wait(lambda:w.grab() and v.paper.pics));pa=v.paper
def at(k,x,y):r=pa.spots[k];return QPoint(round(r.x()+x*pa.zoom-pa.horizontalScrollBar().value()),round(r.y()+y*pa.zoom-pa.verticalScrollBar().value()))
def pd(a,b):
    vp=pa.viewport();QTest.mousePress(vp,Qt.MouseButton.LeftButton,pos=a);QTest.mouseMove(vp,(a+b)/2);QTest.mouseMove(vp,b);QTest.mouseMove(vp,b);QTest.mouseRelease(vp,Qt.MouseButton.LeftButton,pos=b)
pd(at(0,68,95),at(0,260,95));print('elige',repr(v.text))
v.pick('marca');pd(at(0,68,95),at(0,260,95));v.pick('tinta');pd(at(0,300,200),at(0,360,240))
im2=QImage(300,100,QImage.Format.Format_ARGB32);im2.fill(0);p=QPainter(im2);p.setPen(QColor('#12305a'));p.drawLine(0,90,290,5);p.end();casa.STATE.mkdir(parents=True,exist_ok=True);im2.save(str(P.SIGN))
v.pick('firma');QTest.mouseClick(pa.viewport(),Qt.MouseButton.LeftButton,pos=at(0,400,300));v.pick('texto');QTest.mouseClick(pa.viewport(),Qt.MouseButton.LeftButton,pos=at(0,100,300))
print('marcas pdf',[m['t'] for m in pa.sheets[0].marks]);pic('3-pdf');v.pick('tapar');v.find.setText('calabaza');v.search();print('hallados',len(pa.hits));pa.hits=[]
v.b_side.click();v.put([pa.sheets[2],pa.sheets[0],pa.sheets[1]]);pa.go(1);QTest.qWait(200);pa.tool='tapar';pd(at(1,60,120),at(1,340,150));v.turn([0]);v.add([str(D/'dos.pdf')]);print('hojas',len(pa.sheets));pic('4-pdf-paginas')
v.save();out=D/'uno (editado).pdf';print('guarda',wait(lambda:out.exists() and not v.dirty()))
tx=lambda k,f=out:subprocess.run(['pdftotext','-f',str(k),'-l',str(k),str(f),'-'],capture_output=True,text=True).stdout.split('\n')[:3]
print('pag1',tx(1),'pag2 (tapada: sin clave)',tx(2),'pag4',tx(4));print(subprocess.run(['pdfinfo',str(out)],capture_output=True,text=True).stdout.split('Pages')[1][:20])
v.write(pa.sheets[3:5],'suelto');print('suelto',wait(lambda:(D/'uno (suelto).pdf').exists()),tx(1,D/'uno (suelto).pdf'));w.open_path(str(D/'dos.pdf'));v.split();print('separa',wait(lambda:len(list((D/'dos por páginas').glob('*')))==2))
w.open_path(str(D/'carta.docx'));print('word',wait(lambda:'negrita' in w.view.text.toPlainText()));pic('5-word');w.open_path(str(D/'cuentas.xlsx'));print('excel',wait(lambda:w.view.book.count()==2));pic('6-excel');w.open_path(str(D/'lista.csv'));print('csv',wait(lambda:w.view.book.count()==1 and w.view.book.widget(0).item(1,0).text()=='Ana'))
for z in('paquete.zip','paquete.7z','paquete.tar.gz'):
    w.open_path(str(D/z));v=w.view;print(z,wait(lambda:v.tree.topLevelItemCount()>=2 and v.path.endswith(z)),w.more.text());pic('7-'+z)
    for g in (H/'sale').glob('*') if (H/'sale').exists() else []:subprocess.run(['rm','-rf',str(g)])
    r=M.pull(str(D/z),['raro[1].txt','sub'],H/'sale');print('  saca',sorted(x[len(str(H)):] for x in r),(H/'sale/sub/hondo.txt').exists(),(H/'sale/raro[1].txt').read_text())
w.open_path(str(D/'peli.mp4'));v=w.view;print('vídeo',wait(lambda:v.player.position()>600),v.time.text(),w.more.text());v.shot();print('fotograma',[p.name for p in casa.special('Imágenes').glob('peli*')]);pic('8-video')
v.float_();QTest.qWait(700);print('flota',v.glass is not None,v.glass.layer is not None,v.glass.size());v.glass.grab().save('/tmp/fotos/9-flota.png');v.land();print('vuelve',v.stack.count())
print('errores',len(bad),flush=True);os._exit(0)
