from base import *
def f(h):
    w=h.windows[0];w.page('descubre');v=w.pages['descubre']
    for t in (400,1500,2500):
        QTest.qWait(t);w.grab().save(f'/tmp/fotos/d{t}.png')
    def tree(x,n=0):
        for c in x.children():
            if hasattr(c,'geometry') and hasattr(c,'isVisible'):
                g=c.geometry();print('  '*n,type(c).__name__,c.objectName(),(g.x(),g.y(),g.width(),g.height()),c.isVisible(),flush=True)
                if n<4:tree(c,n+1)
    tree(v);return 10
go([('',f)])
