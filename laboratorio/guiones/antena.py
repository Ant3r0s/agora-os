from base import *
def red(d,u):
    def f(h):
        for w in h.windows:
            v=w.pages['workspace'].port;w.page('workspace');h.net_done=lambda *a:None
            v.life.set_net=lambda *a:None;v.life.rate=(d,u);v.life.wish=v.life.net=[d/3e6,u/3e6];print(v.life.lamp(),repr(v.net_text()))
        return 1500
    return f
def toca(h):
    w=h.windows[0];v=w.pages['workspace'].port;p=v.life.lamp();g=w.glass.to_screen(p)-QPointF(v.mapTo(w,QPoint(0,0)));print('en la piedra',v.on_net(g.toPoint()),'fuera',v.on_net(g.toPoint()+QPoint(80,90)))
    QTest.mouseMove(v,g.toPoint());QTest.qWait(200);print(repr(v.toolTip()));QTest.mouseClick(v,Qt.MouseButton.LeftButton,pos=g.toPoint());return 1500
go([('1-quieta',red(0,0)),('2-baja',red(2.4e6,1e5)),('3-sube',red(2e5,2.6e6)),('4-toca',toca)])
