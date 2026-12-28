import sys;sys.path.insert(0,'/tmp/caja')
import base,os,json,subprocess,time
from pathlib import Path
exec(Path('/tmp/caja/mini1.py').read_text().split('def como(')[0].split("import base,os,json,subprocess,time\n",1)[1])
C='-'+('Virtual-0')
def foto_(h,n):
    QTest.qWait(900);done=[];h.submit('foto',lambda:foto.shot(n+'-'+h.windows[-1].output_name),lambda _:done.append(1));until(lambda:done,9,'foto '+n)
def app(h,w,d):
    n=h.native;c=len(n.clients)
    n.launch({'id':'org.nimbo.Archivos.desktop','name':'A','any_new':True,'argv':['/usr/bin/python',str(centro.HERE/'archivos.py'),'--montar',json.dumps([{'tabs':[str(d)],'at':0}])]},w);until(lambda:len(n.clients)==c+1,14,'abrir')
def solapan(h,w):
    v=w.pages['workspace'];R=raw();t=h.native.tiles[w.output_name];bad=[]
    for k in v.shown():
        r=R[k]['rect']
        if R[k]['minimized'] or not h.native.fits(r,[t[k][0],t[k][1],t[k][2],t[k][3]]):bad.append((k[-6:],r,t[k],R[k]['least']))
    for a in v.shown():
        for b in v.shown():
            if a<b:
                x,y=R[a]['rect'],R[b]['rect']
                if x[0]<y[0]+y[2] and y[0]<x[0]+x[2] and x[1]<y[1]+y[3] and y[1]<x[1]+x[3]:bad.append(('SOLAPAN',x,y))
    return bad
def todo(h):
    (H/'.config/nimbo/zonas.json').unlink(missing_ok=True)
    w=h.windows[-1];v=w.pages['workspace'];n=h.native
    for d in (H,'/usr/share','/usr/lib','/etc')+(('/usr','/var') if v.limit()>4 else ()):app(h,w,d)
    ks=[k for k in n.clients];m=len(ks)
    for k in ks:n.minimize(k)
    until(lambda:all(r['minimized'] for r in raw().values()),what='todas minimizadas')
    h.interaction_screen=w.output_name;h.bridge.Utensilio('zonas');until(lambda:w.zonas and w.zonas.isVisible(),what='panel');z=w.zonas
    print('elegidas',len(z.chosen),'de',m,'formas',[f[0] for f in z.forms()],z.note.text());foto_(h,'panel');z.grab().save('/tmp/fotos/panel-g.png')
    z.place();until(lambda:len(v.shown())==m and not any(r['minimized'] for r in raw().values()),what='todas a la vez');QTest.qWait(1500);print('mal',solapan(h,w));foto_(h,'todas')
    a=n.last_applied;QTest.qWait(4500);print('quieto',n.last_applied==a and a is not None,'baja',[x.get('low') for x in n.clients.values()])
    n.maximize(ks[0]);until(lambda:w.covered()==ks[0],what='maximizada');w.open_zones();z=w.zonas
    for f in list(z.forms()):z.pick(f[1]);QTest.qWait(60)
    z.pick(z.forms()[1][1]);z.toggle(z.chosen[-1]);print('ahora',len(z.chosen),[f[0] for f in z.forms()]);z.place();until(lambda:len(v.shown())==m-1 and not w.covered(),what='una menos');QTest.qWait(1500);print('mal',solapan(h,w));foto_(h,'menos')
    w.open_zones();z=w.zonas;[b for b in z.findChildren(QPushButton) if 'Guardar' in b.text()][0].click();print('tuyas',[f[0] for f in z.forms()]);QTest.keyClick(z,Qt.Key.Key_Escape);QTest.qWait(300);print('cerrado',w.zonas is None,'sin tocar',len(v.shown()))
    w.open_zones();QTest.qWait(200);w.open_zones();QTest.qWait(200);print('atajo cierra',w.zonas is None)
    print('gap',n.gap);QTest.qWait(600)
from PyQt6.QtCore import Qt
base.go([('',lambda h:1500),('fin',todo)],300)
