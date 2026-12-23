"""Ejecutor Hermes bajo demanda. Modelo compartido/proxy; ningún motor residente extra."""
import sys,fcntl,json,os,re,secrets,selectors,shutil,socket,subprocess,threading,time,uuid,urllib.request,urllib.error
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
sys.path.insert(0,str(Path.home()/'.local/share/nimbo-centro'))
import nimbo_permisos as policy
HOME=Path.home();BASE=HOME/'.local/share/nimbo-integraciones';STATE=HOME/'.local/state/nimbo/encargos';PROJECTS=HOME/'Documents/Taller/Proyectos';R=Path(os.environ.get('XDG_RUNTIME_DIR',f'/run/user/{os.getuid()}'))
LIMITS={'ram_mib':1400,'seconds':1200,'turns':20,'requests':24}
def list_jobs():
 if not STATE.exists():return []
 result=[]
 for path in sorted(STATE.glob('*.json'),key=lambda p:p.stat().st_mtime,reverse=True)[:30]:
  try:
   data=json.loads(path.read_text())
   if data.get('status') in ('preparando','ejecutando') and time.time()-data.get('at',0)>5:
    import psutil
    try:alive=abs(psutil.Process(data.get('owner_pid',0)).create_time()-data.get('owner_start',0))<.1
    except (psutil.Error,ValueError):alive=False
    if not alive or not (R/('nimbo-encargo-'+data['id'])).exists():
     data.update(status='interrumpido',error='El ejecutor ya no está activo. Puedes continuar el proyecto desde Encargos.',finished=time.time());policy._atomic(path,data)
   result.append(data)
  except (OSError,ValueError):pass
 return result

def cancel(job_id):
 if not re.fullmatch('[a-f0-9]{16}',job_id):raise ValueError('Encargo no válido')
 path=STATE/(job_id+'.json');data=json.loads(path.read_text());unit=data.get('unit','')
 if unit!='nimbo-hermes-'+job_id:raise ValueError('Unidad no válida')
 subprocess.run(['systemctl','--user','stop',unit],check=True,timeout=10,capture_output=True)
 return 'Parada solicitada para '+job_id

def request_from_text(text):
 match=re.match(r'(?is)^(?:hermes|encargo largo|encargo avanzado)\s*[: ,]+(.+)$',text)
 if match:return {'goal':match[1].strip(),'mode':'proyecto'}
 match=re.match(r'(?is)^(?:controla (?:la )?pantalla|maneja (?:la )?pantalla)\s*[: ,]+(.+)$',text)
 if match:return {'goal':match[1].strip(),'mode':'pantalla'}
 return None

class ModelProxy:
 def __init__(self,route,token,progress,frame_root=None):
  self.frame_root=Path(frame_root).resolve() if frame_root else None
  self.route=route;self.token=token;self.progress=progress;self.count=0;self.lock=threading.Lock();self.model_lock=threading.Lock();self.codex=None;self.closed=False
  owner=self
  class Handler(BaseHTTPRequestHandler):
   def log_message(self,*_):pass
   def answer(self,status,data):
    body=json.dumps(data).encode();self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
   def do_GET(self):
    if self.headers.get('Authorization')!='Bearer '+owner.token:return self.answer(401,{'error':{'message':'Sesión no autorizada'}})
    if self.path=='/v1/models':return self.answer(200,{'object':'list','data':[{'id':'nimbo','object':'model'}]})
    self.answer(404,{'error':{'message':'Ruta no disponible'}})
   def do_POST(self):
    try:
     if self.headers.get('Authorization')!='Bearer '+owner.token:return self.answer(401,{'error':{'message':'Sesión no autorizada'}})
     if self.path!='/v1/chat/completions':return self.answer(404,{'error':{'message':'Ruta no disponible'}})
     policy.require('encargos','Modelo de encargo Hermes')
     with owner.lock:
      owner.count+=1
      if owner.count>LIMITS['requests']:raise RuntimeError('Alcanzado el límite de peticiones del encargo')
     size=int(self.headers.get('Content-Length','0'))
     if not 0<size<1_000_000:raise ValueError('Petición demasiado grande')
     data=json.loads(self.rfile.read(size));wants_stream=bool(data.get('stream'));data['stream']=False;data['max_tokens']=min(int(data.get('max_tokens') or 1600),2200)
     policy.require('nube','Motor remoto de Nimbo')
     if owner.route=='codex':
      with owner.model_lock:
       from nimbo_codex import Client
       if owner.codex is None:owner.codex=Client()
       image=None
       if owner.frame_root:
        for message in reversed(data.get('messages',[])):
         if message.get('role')!='tool':continue
         try:
          value=json.loads(message.get('content',''));candidate=Path(value.get('image_file','')).resolve()
          if candidate.is_file() and owner.frame_root in candidate.parents:
           policy.require('pantalla','Enviar captura solicitada a Codex');image=candidate;break
         except (OSError,ValueError,TypeError):pass
       answer=owner.codex.completion(data,image=image)
     else:
      from nimbo_routing import cloud_request
      req=cloud_request(owner.route,data)
      with urllib.request.urlopen(req,timeout=150) as response:answer=json.load(response)
     owner.progress('Modelo efectivo · '+str(answer.get('model','perfil local'))+' · petición '+str(owner.count))
     if wants_stream:
      chunks=[]
      for choice in answer.get('choices',[]):
       delta=dict(choice.get('message',{}))
       for index,call in enumerate(delta.get('tool_calls') or []):call['index']=index
       chunks.append({'index':choice.get('index',0),'delta':delta,'finish_reason':choice.get('finish_reason','stop')})
      event={'id':answer.get('id','nimbo'),'object':'chat.completion.chunk','created':answer.get('created',int(time.time())),'model':answer.get('model','nimbo'),'choices':chunks,'usage':answer.get('usage',{})}
      body=('data: '+json.dumps(event)+'\n\ndata: [DONE]\n\n').encode();self.send_response(200);self.send_header('Content-Type','text/event-stream');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body);self.wfile.flush()
     else:self.answer(200,answer)
    except urllib.error.HTTPError as error:self.answer(502,{'error':{'message':'El proveedor rechazó la petición · HTTP '+str(error.code)}})
    except Exception as error:self.answer(503,{'error':{'message':str(error)[:200]}})
  self.server=ThreadingHTTPServer(('127.0.0.1',0),Handler);self.server.daemon_threads=True;self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
 @property
 def url(self):return 'http://127.0.0.1:'+str(self.server.server_address[1])+'/v1'
 def close(self):
  if self.closed:return
  self.closed=True
  if self.codex:self.codex.close()
  self.server.shutdown();self.server.server_close();self.thread.join(timeout=2)
 def poll(self):return 0 if self.closed else None
 def terminate(self):self.close()
 def kill(self):self.close()
 def wait(self,timeout=None):return 0


def run(request,route,progress=lambda line:None):
 import psutil
 policy.require('encargos','Iniciar Hermes')
 if not isinstance(request,dict):raise ValueError('Encargo no válido')
 goal=str(request.get('goal','')).strip();mode=request.get('mode','proyecto')
 if not 3<=len(goal)<=6000 or mode not in ('proyecto','pantalla'):raise ValueError('Describe el encargo y elige Proyecto o Pantalla')
 if mode=='proyecto':policy.require('archivos','Proyecto Hermes')
 else:policy.require('pantalla','Control de aplicaciones Hermes')
 if psutil.virtual_memory().available<1000*2**20:raise RuntimeError('Menos de 1 GiB de RAM disponible. Cierra aplicaciones o detén encargos desde RAM ↓ antes de iniciar Hermes.')
 from nimbo_routing import selected
 route=route or selected()
 policy.require('nube','Hermes con Codex o OpenRouter')
 lock=open(R/'nimbo-hermes.lock','a')
 try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 except BlockingIOError:lock.close();raise RuntimeError('Hermes ya está trabajando; espera o cancela su encargo en Actividad')
 job=uuid.uuid4().hex[:16];unit='nimbo-hermes-'+job;STATE.mkdir(parents=True,exist_ok=True)
 folder=R/('nimbo-encargo-'+job);folder.mkdir(mode=0o700)
 if mode=='proyecto':
  PROJECTS.mkdir(parents=True,exist_ok=True)
  existing=str(request.get('project','')).strip()
  if existing:
   project=(PROJECTS/existing).resolve()
   if project.parent!=PROJECTS.resolve() or not project.is_dir():raise ValueError('El proyecto debe ser una carpeta existente de Proyectos')
  else:
   label=re.sub(r'[^\w -]','',goal[:45]).strip().replace(' ','-') or 'Proyecto'
   project=PROJECTS/('Nimbo-'+label+'-'+time.strftime('%m%d-%H%M%S'));project.mkdir()
 else:project=folder/'trabajo';project.mkdir()
 record={'id':job,'unit':unit,'owner_pid':os.getpid(),'owner_start':psutil.Process(os.getpid()).create_time(),'goal':goal,'mode':mode,'project':str(project) if mode=='proyecto' else '', 'status':'preparando','at':time.time(),'route':route,'task':request.get('task'),'limits':LIMITS,'events':[],'peak_mib':0}
 path=STATE/(job+'.json')
 def emit(line):
  line=str(line)[:600];record['events']=(record['events']+[line])[-50:];record['last']=line;policy._atomic(path,record);progress(line)
 proxy=None;process=None
 try:
  emit('Hermes · preparando encargo '+job+' · máximo '+str(LIMITS['ram_mib'])+' MiB')
  token=secrets.token_urlsafe(24);proxy=ModelProxy(route,token,emit,folder/'frames')
  config={'id':job,'goal':goal,'mode':mode,'project':str(project),'model_url':proxy.url,'token':token,'limits':LIMITS,'origin':request.get('screen',''),'frames':str(folder/'frames'),'owner_pid':os.getpid(),'owner_start':psutil.Process(os.getpid()).create_time()}
  policy._atomic(folder/'job.json',config)
  command=['systemd-run','--user','--pipe','--wait','--collect','--unit='+unit,'--property=MemoryMax='+str(LIMITS['ram_mib'])+'M','--property=MemorySwapMax=256M','--property=CPUQuota=150%','--property=Nice=10','--property=RuntimeMaxSec='+str(LIMITS['seconds']),'--property=KillMode=control-group',str(BASE/'hermes-env/bin/python'),str(HOME/'.local/share/taller/nimbo_hermes_worker.py'),str(folder/'job.json')]
  process=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,bufsize=0);selector=selectors.DefaultSelector();selector.register(process.stdout,selectors.EVENT_READ);buffer=b'';deadline=time.monotonic()+LIMITS['seconds']+15;last_mem=0;record['status']='ejecutando';emit('Hermes · ejecutando; los pasos siguientes proceden de herramientas reales')
  while time.monotonic()<deadline:
   if not policy.policy()['encargos'] or (mode=='proyecto' and not policy.policy()['archivos']):
    subprocess.run(['systemctl','--user','stop',unit],capture_output=True,timeout=8);raise RuntimeError('Encargo detenido al revocar el permiso')
   if time.monotonic()-last_mem>3:
    last_mem=time.monotonic()
    memory=subprocess.run(['systemctl','--user','show',unit,'-p','MemoryCurrent','--value'],capture_output=True,text=True,timeout=3).stdout.strip()
    if memory.isdigit():record['peak_mib']=max(record['peak_mib'],round(int(memory)/2**20,1))
   if not selector.select(.3):
    if process.poll() is not None:break
    continue
   chunk=os.read(process.stdout.fileno(),65536)
   if not chunk:break
   buffer+=chunk
   if len(buffer)>250_000:raise RuntimeError('Salida de Hermes excesiva')
   while b'\n' in buffer:
    line,buffer=buffer.split(b'\n',1)
    try:event=json.loads(line)
    except ValueError:continue
    if event.get('type')=='result':record['answer']=str(event.get('answer',''))[:15000];record['worker_ok']=bool(event.get('ok'));record['files']=event.get('files',[])[:150]
    elif event.get('type')=='step':emit(event.get('text',''))
  selector.close()
  try:code=process.wait(timeout=4)
  except subprocess.TimeoutExpired:subprocess.run(['systemctl','--user','stop',unit],capture_output=True,timeout=8);raise RuntimeError('Hermes superó su tiempo máximo')
  if code or not record.get('worker_ok'):raise RuntimeError(record.get('answer') or 'Hermes terminó sin una entrega verificada; revisa Actividad')
  record['status']='terminado';record['finished']=time.time();record['requests']=proxy.count;policy._atomic(path,record)
  emit('Hermes · terminado · pico observado '+str(record['peak_mib'])+' MiB · '+str(len(record.get('files',[])))+' archivos comprobados en disco')
  return record.get('answer','')+'\n\n'+('Proyecto guardado: '+str(project)+'\n' if mode=='proyecto' else '')+'Encargo '+job+' · pico observado '+str(record['peak_mib'])+' MiB.'
 except Exception as error:
  record['status']='error';record['error']=str(error)[:300];record['finished']=time.time();policy._atomic(path,record);emit('Hermes · detenido: '+str(error)[:250]);raise
 finally:
  if process and process.poll() is None:subprocess.run(['systemctl','--user','stop',unit],capture_output=True,timeout=8)
  if proxy:proxy.close()
  shutil.rmtree(folder,ignore_errors=True);lock.close()
