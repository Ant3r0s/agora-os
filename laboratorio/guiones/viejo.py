import json,subprocess,sys,os
os.environ.update(XDG_CURRENT_DESKTOP='KDE',KDE_SESSION_VERSION='6')
from pathlib import Path
H=Path.home();sys.path[:0]=[str(H/'.local/share/nimbo-centro'),str(H/'.local/share/taller')]
import propios as p
new=[q for q in p.pieces() if 'Navegador' in str(q) or 'nimbo-dia' in str(q)]
for q in new:q.unlink(missing_ok=True)
old=[str(q) for q in p.pieces() if q not in new]
p.STATE.parent.mkdir(parents=True,exist_ok=True);p.STATE.write_text(json.dumps({'puestos':True,'antes':{'carpetas':'com.system76.CosmicFiles.desktop','terminales':None,'nuevos':old,'conf':{}}}))
p.put();print('puestos',[q.name for q in new if q.exists()]);p.take();print('quedan',[q.name for q in p.pieces() if q.exists()])
