import sys;sys.path.insert(0,'/tmp/caja')
import os,json,subprocess
from pathlib import Path
exec(open('/tmp/caja/mesa.py').read().split("base.go(")[0])
import nimbo_seguir as G,vuelta
for p in (G.PHOTO,G.STATE):p.unlink(missing_ok=True)
real_boot=G.boot;G.boot=lambda:'ayer'
def snap(h):
    import mesas_vista
    f=vuelta.Fotografo(h);f.next=0;f.beat();f.beat();until(lambda:G.photo());print('foto',json.dumps(G.photo(),ensure_ascii=False)[:900]);G.remember(list(h.native.clients.values()));h.windows[0].close_compa('claude');shut(h);return 600
def hello(h):
    G.boot=lambda:'hoy';h.welcome();w=h._welcome;print('tarjeta',w.isVisible(),w.geometry().getRect(),[m.accessibleName() for m in w.maps],'|',vuelta.told());return 900
def put2(h):
    h._welcome.go.click();until(lambda:h.mounting,3);until(lambda:not h.mounting,30);show(h);print('otra vez no sale',(setattr(h,'_welcome',None),h.welcome(),h._welcome)[2]);return 900
def lam(h):h.windows[0].open_compa('mesas');return 900
base.go([('0',lambda h:1800),('1',start),('',snap),('2-hola',hello),('3-puesto',put2),('4-mesas',lam)],500)
