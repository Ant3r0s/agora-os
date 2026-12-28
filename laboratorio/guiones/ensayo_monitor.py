from PyQt6.QtTest import QTest
def antes(M):M.ask=lambda *a,**k:'no'
def ensayo(w):
    for _ in range(60):
        QTest.qWait(50)
        if w.last:break
    w.choose(dict(clave='x',nombre='X',icono='',base=False,memoria=9,cpu=0,pids=[]));w.b_force.show()
