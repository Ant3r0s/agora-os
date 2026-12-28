from base import *
def f(h):
    w=h.windows[0];w.grab().save('/tmp/fotos/escritorio.png')
    for p in ('system','descubre','apps','legacy','agents'):
        w.page(p);QTest.qWait(1300);w.grab().save(f'/tmp/fotos/{p}.png')
    return 10
go([('',f)])
