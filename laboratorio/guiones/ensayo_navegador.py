def antes(M):
    M.vigila.notify=lambda *a:None;M.hub_call=M.extra.hub_call=lambda *a:True;M.escudo.fetch=lambda *a:0
    from PyQt6.QtWidgets import QFileDialog,QInputDialog
    QFileDialog.getOpenFileName=staticmethod(lambda *a,**k:('',''));QFileDialog.getExistingDirectory=staticmethod(lambda *a,**k:'');QInputDialog.getText=staticmethod(lambda *a,**k:('',False))
def ensayo(w):
    from PyQt6.QtTest import QTest
    for u in('data:text/html,a','http://localhost:1/a','http://localhost:1/b'):w.new_tab(u) if u[0]=='h' else None;QTest.qWait(200)
    w.sort()
