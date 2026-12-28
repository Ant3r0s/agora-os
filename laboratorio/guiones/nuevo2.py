import sys;sys.path.insert(0,'/tmp/caja')
from pathlib import Path
exec(Path('/tmp/caja/zonas1.py').read_text().split('def solapan')[0].split("exec(Path",1)[0]);import base,os,json,subprocess,time
exec(Path('/tmp/caja/mini1.py').read_text().split('def como(')[0].split("import base,os,json,subprocess,time\n",1)[1])
def ab(h,w,f,i):
    n=h.native;c=len(n.clients);n.launch({'id':i+'.desktop','name':f,'any_new':True,'argv':['/usr/bin/python',str(centro.HERE/f)]},w);until(lambda:len(n.clients)==c+1,14,'abrir '+f)
def todo(h):
    w=h.windows[0];v=w.pages['workspace']
    for f,i in (('cielo.py','org.nimbo.Tiempo'),('discos.py','org.nimbo.Discos'),('pizarra.py','org.nimbo.Pizarra'),('emojis.py','org.nimbo.Emojis')):ab(h,w,f,i)
    print([(m['app'],m['title'],m.get('least')) for m in h.native.clients.values()]);w.open_zones();QTest.qWait(400);w.zonas.place();until(lambda:len(v.shown())==4,what='cuatro');QTest.qWait(1800)
    done=[];h.submit('foto',lambda:foto.shot('cuatro-Virtual-0'),lambda _:done.append(1));until(lambda:done,9,'foto')
    import isla_lupa;print([r[0] for r in isla_lupa.__dict__.get('ENTRIES',())][:0]);h.bridge.Mirar if hasattr(h.bridge,'Mirar') else 0
    from PyQt6.QtDBus import QDBusInterface,QDBusConnection
    for a,o in (('Tiempo','Tiempo'),('Discos','Discos'),('Pizarra','Pizarra'),('Emojis','Emojis')):print(a,QDBusInterface('org.nimbo.'+a,'/'+o,'org.nimbo.'+a,QDBusConnection.sessionBus()).call('Mirar','').arguments()[:1])
base.go([('',lambda h:1500),('',todo)],300)
