"""Ágora se cae y no vuelve: ¿pide la isla el escritorio de repuesto? Y si vuelve pronto, ¿no lo pide?"""
import os,sys,time,subprocess
from pathlib import Path
H=Path.home();A=H/'.local/share/nimbo-centro';(H/'.config/nimbo').mkdir(parents=True,exist_ok=True);(H/'.config/nimbo/sin-plasma').touch()
S='''
import sys,time
from gi.repository import Gio,GLib
X="""<node><interface name='org.freedesktop.systemd1.Manager'><method name='StartUnit'><arg type='s' direction='in'/><arg type='s' direction='in'/><arg type='o' direction='out'/></method></interface></node>"""
t=time.time()
def call(c,s,p,i,m,a,r):print('PIDE',a.unpack(),time.strftime('%X'),flush=True);r.return_value(GLib.Variant('(o)',('/x',)))
Gio.bus_own_name(Gio.BusType.SESSION,'org.freedesktop.systemd1',0,lambda c,n:c.register_object('/org/freedesktop/systemd1',Gio.DBusNodeInfo.new_for_xml(X).interfaces[0],call,None,None),lambda c,n:print('nombre',n,flush=True),lambda c,n:print('SIN NOMBRE',flush=True))
GLib.MainLoop().run()'''
subprocess.Popen(['python3','-c',S]);time.sleep(1)
def agora():return subprocess.Popen(['python3','-c',"from gi.repository import Gio,GLib;Gio.bus_own_name(Gio.BusType.SESSION,'org.nimbo.Centro',0,None,None,None);GLib.MainLoop().run()"])
p=subprocess.Popen(['python3',str(A/'isla.py')],stdout=open('/tmp/fotos/isla.log','w'),stderr=subprocess.STDOUT,env={**os.environ,'GDK_BACKEND':'wayland'});time.sleep(4)
c=agora();time.sleep(2);c.terminate();print('cae y vuelve',flush=True);time.sleep(3);c=agora();time.sleep(2)
c.terminate();print('cae del todo',time.strftime('%X'),flush=True);time.sleep(43);print('isla viva',p.poll())
