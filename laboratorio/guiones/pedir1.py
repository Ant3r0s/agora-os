src=open('/tmp/caja/mini1.py').read().split('def inner()')[0];exec(src)
import vitral
from PyQt6.QtWidgets import QMenu
def pide(h,w,key,who):
    m=QMenu();vitral.ask_rows(m,w,key);acts=m.actions();print('menú',[a.text() for a in acts],flush=True);acts[who].trigger();QTest.qWait(900)
def cuenta(h):print([(c.key,getattr(c,'follow',None),c.tied.text() if hasattr(c,'tied') else '',c.view.input.placeholderText()) for w in h.windows for c in w.compas],h.facing() and h.facing()[1].get('title'),flush=True)
def all_(h):
    w=h.windows[0];n=h.native;v=w.pages['workspace'];w.toast=lambda *a,**k:print('AVISO',a,flush=True)
    app(h,w,H);a=list(n.clients)[0];QTest.qWait(800)
    head=v.heads[a];bt=next(x for x in head.findChildren(QPushButton) if x.text()=='Pedir');print('botones',[x.text() for x in head.findChildren(QPushButton) if x.isVisible()],bt.toolTip())
    pide(h,w,a,2);cuenta(h);w.grab().save('/tmp/fotos/local-Virtual-0.png')
    pide(h,w,a,0);cuenta(h);w.grab().save('/tmp/fotos/claude-Virtual-0.png')
    n.maximize(a,True);QTest.qWait(1500);print('tapada',w.covered()==a);pide(h,w,a,0);QTest.qWait(1200);cuenta(h);print('visible la lámina',[c.isVisible() for c in w.compas],w.covered())
    if w.asoma:
        b=[x for x in w.asoma.findChildren(QPushButton)] if hasattr(w.asoma,'findChildren') else [];print('asoma',[x.text() for x in b])
    return 100
base.go([('',all_)],100)
