from PyQt6.QtTest import QTest
def antes(M):
    from PyQt6.QtWidgets import QFileDialog as D
    for n,v in (('getOpenFileName',('','')),('getSaveFileName',('','')),('getOpenFileNames',([],'')),('getExistingDirectory','')):setattr(D,n,staticmethod(lambda *a,v=v,**k:v))
    M.ask=lambda *a,**k:('no',{x[0]:'' for x in a[3]}) if len(a)>3 and a[3] else 'no'
def ensayo(w):
    import faulthandler;faulthandler.dump_traceback_later(24,exit=False)
    w.shell.queue=[{'fuente':'youtube','id':f'x{k}','titulo':f'Canción {k}','autor':'Alguien','dura':200,'album':'','cara':'','url':''} for k in range(4)];w.shell.song=w.shell.queue[0]
    QTest.qWait(600)
