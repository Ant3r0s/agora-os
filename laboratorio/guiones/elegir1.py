import subprocess,os,time,sys,threading
from pathlib import Path
H=Path.home();B=H/'.local/share/nimbo-centro'
for n in('Documentos','Descargas/Fotos de prueba','Imágenes'):(H/n).mkdir(parents=True,exist_ok=True)
from PIL import Image
for k,c in enumerate(('#ee4f9b','#25c0c8','#f5b21d')):Image.new('RGB',(400,300),c).save(H/f'Descargas/foto {k}.png')
for n in('contrato.pdf','apuntes.txt','cuentas.xlsx'):(H/'Descargas'/n).write_text('x')
p=H/'.local/share/xdg-desktop-portal/portals';p.mkdir(parents=True,exist_ok=True)
(p/'nimbo.portal').write_text('[portal]\nDBusName=org.freedesktop.impl.portal.desktop.nimbo\nInterfaces=org.freedesktop.impl.portal.FileChooser;\nUseIn=KDE\n')
c=H/'.config/xdg-desktop-portal';c.mkdir(parents=True,exist_ok=True)
(c/'kde-portals.conf').write_text('[preferred]\ndefault=kde\norg.freedesktop.impl.portal.FileChooser=nimbo;kde\n')
e=subprocess.Popen(['/usr/bin/python',str(B/'elegir.py')])
time.sleep(4)
from gi.repository import Gio,GLib
bus=Gio.bus_get_sync(Gio.BusType.SESSION)
portal=subprocess.Popen(['/usr/lib/xdg-desktop-portal','-v','-r'],stdout=open('/tmp/fotos/portal.log','w'),stderr=subprocess.STDOUT,env={**os.environ,'XDG_CURRENT_DESKTOP':'KDE'})
time.sleep(3)
os.system('grep -i "filechooser\\|nimbo" /tmp/fotos/portal.log | head -8')
cap=lambda n:subprocess.run(['spectacle','-b','-n','-f','-o',f'/tmp/fotos/{n}.png'],timeout=15) if 0 else None
def call(method,title,opts,then):
    out=[]
    def came(b,r):
        try:out.append(b.call_finish(r).unpack())
        except Exception as x:out.append(repr(x))
    bus.call('org.freedesktop.impl.portal.desktop.nimbo','/org/freedesktop/portal/desktop','org.freedesktop.impl.portal.FileChooser',method,GLib.Variant('(osssa{sv})',('/org/freedesktop/portal/desktop/request/x/'+method,'app','',title,opts)),None,0,30000,None,came)
    ctx=GLib.MainContext.default();end=time.time()+3
    while time.time()<end:ctx.iteration(False);time.sleep(.01)
    then()
    end=time.time()+3
    while time.time()<end and not out:ctx.iteration(False);time.sleep(.01)
    print(method,out,flush=True)
V=GLib.Variant
def key(*k):
    pass
flt=V('a(sa(us))',[('Imágenes',[(0,'*.png'),(1,'image/*')]),('Todo',[(0,'*')])])
close=lambda m:lambda:bus.call_sync('org.freedesktop.impl.portal.desktop.nimbo','/org/freedesktop/portal/desktop/request/x/'+m,'org.freedesktop.impl.portal.Request','Close',None,None,0,3000,None)
call('OpenFile','Abrir una foto',{'filters':flt,'current_folder':V('ay',str(H/'Descargas').encode()+b'\0'),'multiple':V('b',True),'choices':V('a(ssa(ss)s)',[('enc','Codificación',[('u','UTF-8'),('l','Latín')],'u'),('ro','Solo lectura',[],'true')])},close('OpenFile'))
call('SaveFile','Guardar',{'current_name':V('s','informe.pdf'),'current_folder':V('ay',str(H/'Descargas').encode()+b'\0')},close('SaveFile'))
print('vive',e.poll())
portal.kill();e.kill();os._exit(0)
