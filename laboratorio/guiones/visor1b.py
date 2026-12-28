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
def pic(n):QTest.qWait(250);w.grab().save(f'/tmp/fotos/{n}.png')
o=P.behind
def b_(ow,fn,done,*r):
    def g(v):print('  got',type(v).__name__,str(v)[:300] if isinstance(v,Exception) else '',flush=True);done(v)
    return o(ow,fn,g,*r)
P.behind=b_
sh=V.Programa(app);w=sh.open([])
N=[0]
from PyQt6.QtCore import QObject,QEvent
class C(QObject):
    def eventFilter(s,o,e):
        if e.type()==QEvent.Type.UpdateRequest:N[0]+=1
        return False
f_=C();w.installEventFilter(f_)
def alive_(n):
    a=N[0];w.update();QTest.qWait(300);print('   pinta',n,N[0]-a,w.windowHandle().isExposed(),w.isVisible(),flush=True)
alive_('0')
QTest.qWait(300);pic('0-vacio')
w.open_path(str(D/'foto 1.png'));v=w.view;print('foto',wait(lambda:not v.foto.image.isNull() and len(w.row)==3),w.more.text())
QTest.keyClick(w,Qt.Key.Key_Right);wait(lambda:'foto 2' in w.path and '2 de 3' in w.more.text());print('orden',[Path(r).name for r in w.row]);QTest.keyClick(w,Qt.Key.Key_Left);wait(lambda:'foto 1.' in w.path);QTest.qWait(300)
alive_('1')
v.b_mark.click();fo=v.foto
def drag(tool,a,b):
    fo.set_tool(tool);box,s=fo.spot(),fo.scale();q=[QPoint(round(box.x()+x*s),round(box.y()+y*s)) for x,y in(a,b)];QTest.mousePress(fo,Qt.MouseButton.LeftButton,pos=q[0]);QTest.mouseMove(fo,(q[0]+q[1])/2);QTest.mouseMove(fo,q[1]);QTest.mouseRelease(fo,Qt.MouseButton.LeftButton,pos=q[1])
drag('flecha',(500,420),(600,350));drag('tapar',(50,165),(480,225));drag('marco',(50,70),(560,135));drag('fluor',(60,110),(500,110));drag('lapiz',(700,100),(800,200))
QInputDialog.getMultiLineText=staticmethod(lambda *a,**k:('Mira\nesto',True));drag('texto',(640,60),(640,60));drag('numero',(850,450),(850,450));pic('1-marcas');print('marcas',len(fo.marks),fo.flat().pixelColor(100,200).name())
alive_('2')
v.save_copy();wait(lambda:'marcada' in w.path);QTest.qWait(400);print('copia',Path(w.path).name,v.dirty())
alive_('3')
v.read();print('ocr',wait(lambda:'caldera' in QApplication.clipboard().text()),repr(QApplication.clipboard().text()),'182' in QApplication.clipboard().text());v.said.hide()
alive_('4')
drag('recorte',(100,50),(500,300));pic('2-recorte');v.foto.cut();print('recortada',fo.image.width(),fo.image.height());v.replace();QTest.qWait(500);print('sustituida',QImage(w.path).size(),v.dirty());v.to_pdf();print('a pdf',[f.name for f in D.glob('*marcada*.pdf')])
alive_('5')
w.open_path(str(D/'uno.pdf'));v=w.view;print('pdf',w.more.text(),wait(lambda:v.paper.pics));pa=v.paper

print(len(pa.pics),pa.asked,pa.sheets,pa.zoom,flush=True);os._exit(0)
