import time
from gi.repository import Gio, GLib
b=Gio.bus_get_sync(Gio.BusType.SESSION);P='/modules/kdeconnect/devices/abc';C='org.kde.kdeconnect.device.conversations';now=int(time.time()*1000)
X='''<node><interface name="org.kde.kdeconnect.daemon"><method name="devices"><arg type="b" direction="in"/><arg type="b" direction="in"/><arg type="as" direction="out"/></method></interface>
<interface name="org.kde.kdeconnect.device"><property name="name" type="s" access="read"/><property name="isReachable" type="b" access="read"/></interface>
<interface name="%s"><method name="activeConversations"><arg type="av" direction="out"/></method><method name="requestAllConversationThreads"/><method name="requestConversation"><arg type="x" direction="in"/><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
<method name="replyToConversation"><arg type="x" direction="in"/><arg type="s" direction="in"/><arg type="av" direction="in"/></method><method name="sendWithoutConversation"><arg type="av" direction="in"/><arg type="s" direction="in"/><arg type="av" direction="in"/></method></interface></node>'''%C
def msg(body,num,ago,kind,read,th,i):return GLib.Variant('(isa(s)xiixixa(xsss))',(1,body,[(num,)],now-ago*60000,kind,read,th,i,1,[]))
T=[msg('Vale, nos vemos allí a las ocho','+34600111222',3,1,0,1,30),msg('Tu pedido llega mañana entre las 9 y las 14 h','CORREOS',300,1,1,2,31),msg('Gracias!!','+34611222333',4000,2,1,3,32)]
H=[msg('¿Quedamos hoy?','+34600111222',20,2,1,1,20),msg('Sí, pero algo más tarde, que salgo de trabajar a las siete y media y tengo que pasar por casa','+34600111222',12,1,1,1,21),msg('Perfecto, a las ocho en la puerta','+34600111222',8,2,1,1,22),T[0]]
def emit(m):b.emit_signal(None,P,C,'conversationUpdated',GLib.Variant('(v)',(m,)));return False
def call(_b,_s,path,face,name,args,r):
    if name=='devices':return r.return_value(GLib.Variant('(as)',(['abc'],)))
    print(name,args.print_(True),flush=True)
    if name=='activeConversations':return r.return_value(GLib.Variant('(av)',(T,)))
    r.return_value(None)
    if name=='requestConversation':
        for k,m in enumerate(H):GLib.timeout_add(100+60*k,emit,m)
    if name=='replyToConversation':GLib.timeout_add(500,emit,msg(args.unpack()[1],'+34600111222',0,2,1,1,40))
prop=lambda _b,_s,p,i,n:GLib.Variant('s','Pixel') if n=='name' else GLib.Variant('b',True)
n=Gio.DBusNodeInfo.new_for_xml(X).interfaces
b.register_object('/modules/kdeconnect',n[0],call,None,None);b.register_object(P,n[1],call,prop,None);b.register_object(P,n[2],call,None,None)
Gio.bus_own_name_on_connection(b,'org.kde.kdeconnect',0,None,None);GLib.MainLoop().run()
