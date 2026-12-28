"""Cuotas agregadas de Codex, sin ejecutar un turno ni leer credenciales."""
import json,math,os,time
from pathlib import Path
from nimbo_permisos import _atomic
CACHE=Path(os.environ.get('XDG_RUNTIME_DIR',f'/run/user/{os.getuid()}'))/'nimbo-codex-cuotas.json'
def read():
 try:
  value=json.loads(CACHE.read_text())
  return value if isinstance(value,dict) and isinstance(value.get('windows'),list) else {}
 except (OSError,ValueError):return {}
def normalize(data):
 buckets=data.get('rateLimitsByLimitId') or {}
 bucket=buckets.get('codex') or data.get('rateLimits') or {}
 windows=[]
 for key in ('primary','secondary'):
  w=bucket.get(key)
  if not isinstance(w,dict):continue
  used=w.get('usedPercent');minutes=w.get('windowDurationMins');reset=w.get('resetsAt')
  if isinstance(used,bool) or not isinstance(used,(int,float)) or not math.isfinite(used) or not 0<=used<=100:continue
  if not isinstance(minutes,(int,float)) or isinstance(minutes,bool) or not math.isfinite(minutes) or minutes<=0:minutes=None
  label='Semanal' if minutes==10080 else 'Diaria' if minutes==1440 else f'Ventana {minutes/60:g} h' if minutes and minutes%60==0 else f'Ventana {minutes:g} min' if minutes else 'Ventana de uso'
  reset=reset if isinstance(reset,(int,float)) and not isinstance(reset,bool) and math.isfinite(reset) and reset>0 else None
  windows.append({'label':label,'minutes':minutes,'used':used,'remaining':round(100-used,1),'reset':reset})
 return {'ok':bool(windows),'at':time.time(),'windows':windows,'error':'' if windows else 'Codex no devuelve cuotas para esta cuenta.'}
def remember(data):
 value=normalize(data)
 if value['ok']:_atomic(CACHE,value)
 return value
def fetch():
 try:
  from nimbo_codex import Client
  with Client() as client:data=client.rpc('account/rateLimits/read',{})
  result=normalize(data)
  if result['ok']:_atomic(CACHE,result);return result
  raise RuntimeError(result['error'])
 except Exception as error:
  old=read();old.update(ok=False,error=str(error)[:160]);_atomic(CACHE,old);return old
