import os,sys
sys.path[:0]=[os.path.expanduser('~/.local/share/nimbo-centro'),os.path.expanduser('~/.local/share/taller')]
import melodia as M
from PyQt6.QtCore import QTimer
import melodia_sonido as S
class Mudo(S.QProcess):
    def start(s,prog,args):super().start(prog,['--ao=null',*args])
S.QProcess=Mudo
_i=M.Programa.__init__
def init(s,app):
    _i(s,app);QTimer.singleShot(17000,lambda:(print('CIERRO la ventana',flush=True),s.windows[0].close(),QTimer.singleShot(700,lambda:print('sigue sonando',s.stays,'ventanas',len(s.windows),flush=True))))
    t=QTimer(s,interval=3000);t.timeout.connect(lambda:print('   [música] ventanas',len(s.windows),'suena',s.stays,flush=True));t.start()
M.Programa.__init__=init
sys.argv=['melodia.py']+sys.argv[1:]
import casa;sys.exit(casa.start(M.Programa))
