"""Controles propios de Nimbo, no una caja aislada para el sistema operativo."""
import fcntl,json,os,tempfile,time
from pathlib import Path
CONFIG=Path.home()/'.config/nimbo/permisos.json'
RUNTIME=Path(os.environ.get('XDG_RUNTIME_DIR',f'/run/user/{os.getuid()}'))
NAMES={'microfono':'Micrófono','pantalla':'Pantalla y control visual','nube':'IA en la nube','encargos':'Encargos de agentes','archivos':'Archivos de los agentes'}
_cache_stamp=None
_cache=None
_last={}
class Denied(RuntimeError):pass

def policy():
 global _cache_stamp,_cache
 try:
  stat=CONFIG.stat();stamp=(stat.st_mtime_ns,stat.st_ino)
 except FileNotFoundError:return dict.fromkeys(NAMES,True)
 if stamp!=_cache_stamp:
  try:
   data=json.loads(CONFIG.read_text());_cache={key:data.get(key,True) is True for key in NAMES}
  except (OSError,ValueError,TypeError,AttributeError):_cache=dict.fromkeys(NAMES,False)
  _cache_stamp=stamp
 return _cache.copy()

def _atomic(path,data):
 path.parent.mkdir(parents=True,exist_ok=True)
 fd,tmp=tempfile.mkstemp(prefix=path.name+'.',dir=path.parent)
 try:
  with os.fdopen(fd,'w') as stream:json.dump(data,stream);stream.flush();os.fsync(stream.fileno())
  os.replace(tmp,path)
 finally:
  if os.path.exists(tmp):os.unlink(tmp)

def set_permission(key,value):
 if key not in NAMES or type(value) is not bool:raise ValueError('Permiso no válido')
 CONFIG.parent.mkdir(parents=True,exist_ok=True)
 with open(CONFIG.with_suffix('.lock'),'a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX);data=policy();data[key]=value;_atomic(CONFIG,data)
 return data

def usage():
 try:return json.loads((RUNTIME/'nimbo-permisos-uso.json').read_text())
 except (OSError,ValueError):return {}

def require(key,note=''):
 if key not in NAMES:raise ValueError('Permiso desconocido')
 if not policy()[key]:raise Denied(f'{NAMES[key]} desactivado en Centro → Rutinas y permisos.')
 # Último acceso autorizado: no fingir que es una sesión actualmente activa.
 now=time.monotonic()
 if now-_last.get(key,-10)>3:
  _last[key]=now
  with open(RUNTIME/'nimbo-permisos-uso.lock','a') as lock:
   fcntl.flock(lock,fcntl.LOCK_EX);data=usage();data[key]={'at':time.time(),'note':note[:80]};_atomic(RUNTIME/'nimbo-permisos-uso.json',data)

def require_job(job):
 require('encargos','Inicio de paso de agente')
 if job[0] in ('forge','files','research'):require('archivos','Agente '+job[0])
 if job[1]=='nube_consulta':require('nube','Consulta de agente')
