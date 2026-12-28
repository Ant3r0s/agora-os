import sys,os,time,json,subprocess
from pathlib import Path
from datetime import datetime,timedelta
H=Path.home();B=H/'.local/share/nimbo-centro';sys.path[:0]=['/tmp/caja',str(B),str(H/'.local/share/taller')]
import faulthandler;faulthandler.enable()
for d in('.local/share/nimbo-agenda','.local/share/nimbo-notas','.local/share/nimbo-contactos','.local/share/nimbo-correo','.local/share/nimbo-fotos','.local/share/nimbo-musica','Documents/Notas','Pictures'):subprocess.run(['rm','-rf',str(H/d)])
import agenda_motor as A,notas_motor as N,contactos_motor as C,correo_motor as M,fotos_motor as F,hoy_motor as Y,correo_luego as L,vitral,casa,lazos
from PyQt6.QtTest import QTest
from PyQt6.QtGui import QIcon,QImage,QPainter,QColor
from PyQt6.QtWidgets import QApplication,QPushButton
bad=[]
def oops(*a):
    import traceback;traceback.print_exception(*a);bad.append(1)
sys.excepthook=oops
app=QApplication(['h']);app.setQuitOnLastWindowClosed(False);QIcon.setThemeName('ÁgoraGlass');vitral.choose(os.environ.get('HORA') or 'noche');vitral.install(app)
ran=[];lazos._run=lambda a:ran.append([str(x)[-70:] for x in a])
import hoy as V
sh=V.Programa(app);w=sh.open();QTest.qWait(1500);w.grab().save('/tmp/fotos/1-vacio.png');print('vacío',w.said.text());w.close();QTest.qWait(200)
now=datetime.now().replace(second=0,microsecond=0)
def cita(t,h,**k):
    d=now.replace(hour=h,minute=0);A.save({'titulo':t,'inicio':d.isoformat(timespec='minutes'),'fin':(d+timedelta(hours=1)).isoformat(timespec='minutes'),'todo':0,'sitio':'','notas':'','regla':'','aviso':None,'cal':'mia','zona':'',**k})
base=A.calendars();print('calendarios',[c['id'] for c in base]);k=dict(cal=base[0]['id'])
cita('Dentista',(now.hour+2)%24,sitio='Calle Mayor 3',**k);cita('Llamar al seguro',max(0,now.hour-3),**k)
N.save({'id':'','titulo':'Casa','texto':'- [ ] Cambiar la bombilla\n- [x] Regar\n- [ ] Pedir cita para la caldera'})
C.save({'nombre':'Marta Ruiz','correos':['marta@x.es'],'telefonos':[],'cumple':f'1990-{now.month:02}-{now.day:02}'})
M.save_accounts([{'correo':'yo@localhost.test','imap':'localhost','smtp':'localhost'}]);a=M.Cuenta(M.accounts()[0])
with a.db() as db:
    db.execute("INSERT INTO carpetas(nombre,papel,validez,sin_leer,orden) VALUES('INBOX','entrada',1,3,0),('Enviados','enviados',1,0,1)")
    def put(f,u,de,n,to,s,ago,mk='',body=''):db.execute("INSERT INTO mensajes(carpeta,uid,ident,hilo,de,nombre,para,asunto,fecha,marcas,asoma,peso) VALUES(?,?,?,?,?,?,?,?,?,?,?,1)",(f,u,f'<{f}{u}>',f'h{f}{u}',de,n,to,s,time.time()-ago,mk,body))
    put('INBOX',1,'marta@x.es','Marta','yo@localhost.test','¿Comemos el martes?',3600);put('INBOX',2,'noreply@tienda.com','Tienda','yo','Oferta',300);put('INBOX',3,'luis@x.es','Luis Gil','yo','El contrato',7000);put('INBOX',4,'viejo@x.es','Viejo','yo','Antiguo',9*86400);put('INBOX',5,'otra@x.es','Otra Persona','yo','Hola',200)
    put('Enviados',1,'yo@localhost.test','yo','Luis Gil <luis@x.es>','Presupuesto cocina',5*86400,'\\Seen','¿Te parece bien?');put('Enviados',2,'yo@localhost.test','yo','Marta <marta@x.es>','Gracias',5*86400,'\\Seen','Todo bien.')
(H/'.local/state/nimbo').mkdir(parents=True,exist_ok=True);casa.write_json(H/'.local/state/nimbo/correo-borradores.json',[{'ident':'b1','asunto':'Vacaciones','para':'ana@x.es, ','entero':'Hola'}])
P=H/'Pictures';P.mkdir(exist_ok=True)
for i,c in enumerate(('#ff8f6b','#25c0c8')):
    im=QImage(900,600,QImage.Format.Format_RGB32);im.fill(QColor(c));im.save(str(P/f'IMG_{now.year-1-i}{now.month:02}{now.day:02}_1200{i}0.jpg'))
F.add_folder(P) if P not in F.folders() else None;F.scan()
casa.write_json(H/'.local/share/nimbo-musica/cola.json',{'cola':[{'titulo':'Canción de prueba','autor':'Alguien','fuente':'archivo'}],'k':0})
got=Y.everything();print({k:([r['titulo'] for r in v] if isinstance(v,list) else v and v['titulo']) for k,v in got.items()});print(Y.sentence(got))
sh.open();QTest.qWait(1800);w=sh.windows[0];w.show_sky([{'t':time.time()+3600*i,'temp':8+i,'pop':70 if i==4 else 5,'code':1} for i in range(12)]);QTest.qWait(200);w.grab().save('/tmp/fotos/2-lleno.png');print(w.said.text())
w.resize(460,700);QTest.qWait(300);w.grab().save('/tmp/fotos/3-estrecho.png');sb=w.area.horizontalScrollBar();print('de lado',w.area.widget().width()<=w.area.viewport().width(),w.width())
for b in w.findChildren(V.Losa):b.click()
print('abre',len(ran),[r[-1] for r in ran][:12])
d=datetime(2026,12,28,9);print('toca',Y.due(d,{}),Y.due(d,{'dia':'2026-12-28'}),Y.due(d,{'cada_dia':False}),'de madrugada',Y.due(datetime(2026,12,29,2),{'dia':'2026-12-28'}))
w.each.setChecked(False);print('guardado',Y.load());w.each.setChecked(True)
w.close();print('errores',len(bad),flush=True);os._exit(0)
