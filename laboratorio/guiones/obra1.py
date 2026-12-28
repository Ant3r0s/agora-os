from base import *
import json
H=Path.home();import proyectos as P,vitral_ciudad as VC
P.FILE.unlink(missing_ok=True);P.CITY.unlink(missing_ok=True);VC.read_projects()
def espera(hub,t=9000):
    k=0
    while k<t and ({'proyectos','ciudad-nueva'}&set(hub.jobs) or k<1600):QTest.qWait(200);k+=200
    return k
def base_(hub):
    names=['Libro de cocina','Web del bar','Tesis','Fotos','Casa','Oposición','Juego','Canal']
    sig=VC.city(VC.HOURS and centro.vitral.hour(),'ciudad').copy()
    for k,n in enumerate(names[:int(os.environ.get('P') or 5)]):
        d=H/'Proyectos'/n;d.mkdir(parents=True,exist_ok=True)
        for q in range([2,20,70,140,300,4,0,30][k]):(d/f'nota {q}.txt').write_text('x')
        P.add(str(d))
    p=P.load()[0];P.add_web(p['id'],'https://receta.es/pan','Pan de casa');P.add_web(p['id'],'https://receta.es/bizcocho','Bizcocho')
    import hilo;hilo.note(p['carpeta']+'/nota 1.txt','web','Receta','https://receta.es/pan')
    t=time.time();hub.projects();print('tarda',espera(hub),'ms',round(time.time()-t,1),[(a['n'],a['nivel']) for a in VC.PROJ])
    n=VC.city(centro.vitral.hour(),'ciudad');import numpy as np
    A=lambda i:np.frombuffer(i.constBits().asstring(i.sizeInBytes()),np.uint8).reshape(i.height(),-1).astype(int)
    print('cambia %.1f %% de la ciudad'%(100*(abs(A(sig)-A(n))>24).mean()))
def toca(hub):
    for w in hub.windows:
        g=w.glass;got=[]
        for a in VC.PROJ:
            s=VC.site(g.scene,a['id']);x=g.agent_at(g.to_screen(QPointF(s['x'],s['y']-s['h']*.4)));got.append((a['n'],x and x['lugar']))
        bad=[r for r in got if r[0]!=r[1]];print(g.scene,'se tocan',len(got)-len(bad),'de',len(got),bad)
        miss=[a['lugar'] for a in VC.AG if g.agent_at(g.to_screen(QPointF(VC.site(g.scene,a['id'])['x'],VC.site(g.scene,a['id'])['y']-VC.site(g.scene,a['id'])['h']*.4))) is not a];print('especialistas que ya no se tocan',miss)
def entra(hub):
    w=hub.windows[0];c=w.open_compa('proyecto');c.show(VC.PROJ[0]['id']);QTest.qWait(1200);print('dentro',c.data and (c.data['cuantos'],len(c.data['archivos']),len(c.data['origen'])))
def lista(hub):
    c=hub.windows[0].open_compa('proyecto');c.show('');QTest.qWait(900);print('ideas',c.tips)
def quita(hub):
    c=hub.windows[0].open_compa('proyecto');c.drop(P.load()[0]);espera(hub);print('quedan',len(VC.PROJ),'carpeta sigue',(H/'Proyectos/Libro de cocina').is_dir());w=hub.windows[0]
    w.close_compa('proyecto');w.bring(VC.PROJ[0],VC.BY_ID['forge']);QTest.qWait(600);s=w.compas[-1].session;print('trabaja en',s.conv['cwd'])
go([('',base_),('ciudad',toca),('dentro',entra),('lista',lista),('',quita)])
