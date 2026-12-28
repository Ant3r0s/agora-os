"""Los dos casos raros: señalar un icono con la barra encogida, y la esquina con dos pantallas."""
import re
src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
def va(h):
    w=h.windows[0];w.page('workspace');T(900);v=w.pages['workspace'];o=w.sc.geometry().topLeft();R=Raton()
    p=subprocess.Popen(['python3','-c',APP.replace('%s','Uno')]);T(3500);v.roomy(True);T(1200)
    d=w.dock
    for n in (1,2,9):
        k,x,_s=d.spots()[0][n];to=(o.x()+d.left+x,o.y()+d.bar().center().y());R.go(*to,T)
        for i in range(4):
            T(250);print(n,'pide',[round(q) for q in to],'ratón',R.at(),'señala',d.index,'bajo el ratón',d.underMouse(),'dice',h.vistas.said,flush=True)
        bg(lambda:foto.shot(f'icono{n}',w.output_name))
    R.go(o.x()+w.width()//2,o.y()+300,T);T(500)
    e=v.edges['abajo','derecha'];say=[]
    for name in ('edge_take','edge_pull','edge_drop'):
        old=getattr(v,name);setattr(v,name,lambda *a,_o=old,_n=name:(say.append((_n,a)),_o(*a))[1])
    c=e.mapToGlobal(e.rect().center());print('esquina',e.geometry().getRect(),(c.x(),c.y()));R.go(c.x(),c.y(),T);T(200);print('ratón',R.at(),'encima',e.underMouse(),e.hot)
    t=time.process_time();c0=time.monotonic();R.drag((c.x(),c.y()),(c.x()-300,c.y()-220),T);print('cpu',round((time.process_time()-t)/(time.monotonic()-c0)*100),'%');print(len(say),say[:2],say[-2:],v.inset(),w.slim,flush=True)
    T(900);tell(h,w,'tras la esquina');p.kill();return 100
base.go([('',va)])
