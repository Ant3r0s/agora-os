from base import *
import lazos
lazos.FILE.unlink(missing_ok=True)
A=[('nota','cita',9),('correo','persona',5),('foto','persona',2),('cancion','nota',3),('archivo','correo',1),('web','nota',14),('charla','cita',2)]
for a,b,n in A:
    for k in range(n):lazos.une((a,f'{a}{k}',f'{a.title()} de prueba {k}'),(b,f'{b}{k}',f'{b.title()} de prueba {k}'),'Claude' if k==0 else '')
def ver(h):
    t=time.time()
    while not h.bridges and time.time()-t<9:QTest.qWait(200)
    print('puentes',len(h.bridges));w=h.windows[0];w.page('workspace');QTest.qWait(1500);return 900
def raton(h):
    w=h.windows[0];v=w.pages['workspace'].port;v.life.focus='research';v.update();print(repr(w.friends('research')))
    t=time.perf_counter()
    for _ in range(20):v.grab()
    a=(time.perf_counter()-t)/20;b=v.life.bridges;v.life.bridges=[];t=time.perf_counter()
    for _ in range(20):v.grab()
    print('por cuadro %.1f ms con, %.1f sin'%(a*1000,(time.perf_counter()-t)/20*1000));v.life.bridges=b;return 600
def lamina(h):h.windows[0].open_compa('lazos');h.windows[0].pages['workspace'].port.life.focus=None;return 1500
go([('1-ciudad',ver),('2-raton',raton),('3-lamina',lamina)])
