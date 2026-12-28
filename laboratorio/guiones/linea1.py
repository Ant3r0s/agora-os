from base import *
def f(h):
    w=h.windows[0];QTest.qWait(600)
    for n,x in(('Ágora',w.pill),('hora',w.system_strip)):
        p=x.mapTo(w,QPoint(0,0));print(n,'arriba',p.y(),'alto',x.height(),'centro',p.y()+x.height()/2)
    return 100
go([('',f)],100)
