from base import *
import espacio_vista as EV, vitral_vida as VV, vitral, resource, time as T
acc={}
def wrap(cls,name):
    f=getattr(cls,name)
    def g(*a,**k):
        t=T.perf_counter()
        try:return f(*a,**k)
        finally:
            r=acc.setdefault(cls.__name__+'.'+name,[0,0]);r[0]+=1;r[1]+=T.perf_counter()-t
    setattr(cls,name,g)
for c,n in ((EV.Mesa,'paintEvent'),(EV.Mesa,'live'),(EV.Mesa,'moving'),(EV.Mesa,'paint_names'),(EV.Mesa,'paint_net'),(VV.Life,'paint'),(VV.Life,'step'),(vitral.GLGlass,'paintGL'),(VV.Life,'paint_plaza'),(VV.Life,'paint_thread'),(VV.Life,'paint_mover')):
    if hasattr(c,n):wrap(c,n)
def medir(tag,s=8):
    acc.clear();a=resource.getrusage(resource.RUSAGE_SELF);t=T.monotonic();QTest.qWait(s*1000);b=resource.getrusage(resource.RUSAGE_SELF);d=T.monotonic()-t
    print(f'## {tag}: cpu {100*(b.ru_utime+b.ru_stime-a.ru_utime-a.ru_stime)/d:.1f}%',flush=True)
    for k,(n,x) in sorted(acc.items(),key=lambda r:-r[1][1]):print(f'   {k:22} {n/d:6.1f}/s {1000*x/max(1,n):7.2f} ms {100*x/d:5.1f}%',flush=True)
def a(h):
    QTest.qWait(6000);print('mem',[l for l in open('/proc/self/smaps_rollup') if l.startswith(('Pss:','Pss_Anon'))]);[medir('ciudad quieta',4),print('RSS',open('/proc/self/statm').read().split()[1]),medir('otra vez',8),print('RSS',open('/proc/self/statm').read().split()[1])];return 100
def b(h):
    w=h.windows[0];QTimer.singleShot(200,lambda:w.page('files') if 0 else w.glass.view(True));medir('lamina',3);return 100
if os.environ.get("Q")=="fija":go([("r0",lambda h:3000),("r1",lambda h:300),("r2",lambda h:300)],200)
go([('r1',a)],200)
