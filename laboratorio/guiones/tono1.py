from base import *
import tono,json,random,resource
from PIL import Image
F={'fuego':[{'c':'#f07d1d','p':1.0}],'verde':[{'c':'#1be045','p':1.0}],'varios':[{'c':'#1b59e0','p':.4},{'c':'#e01b6a','p':.35},{'c':'#f5b21d','p':.25}],'plata':[{'c':'#a9b8c6','p':1.0}]}
def put(n,on=True):tono.write({'titulo':'x','autor':'y','suena':on,'colores':F[n]} if n else {})
def look(n):
    def f(h):put(n);return 2600
    return f
def page(h):h.windows[0].page('control');return 1500
def cost(h):
    put('fuego');QTest.qWait(1500);g=h.windows[0].glass;h.windows[0].page('workspace');QTest.qWait(1500)
    def m(t):
        a,c=g.frames,resource.getrusage(0);t0=time.monotonic();QTest.qWait(t);b=resource.getrusage(0);s=time.monotonic()-t0;return f'{(g.frames-a)/s:.1f} fps, {100*(b.ru_utime+b.ru_stime-c.ru_utime-c.ru_stime)/s:.0f}% cpu'
    print(type(g).__name__,'sonando',m(4000));put('fuego',False);QTest.qWait(1500);print('en pausa',m(3000));put('');QTest.qWait(3500);print('sin música',m(3000),'brillo',g.glow,'motor',g.engine.isActive(),flush=True);return 100
go([('normal',lambda h:200),*[(n,look(n)) for n in ('fuego','verde','varios')],('dia',page),('fin',cost)],200)
