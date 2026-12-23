"""Puente Telegram → cola local de Nimbo. El bot no ejecuta texto como shell."""
import json,os,re,secrets,socket,subprocess,time,urllib.request,urllib.error
from pathlib import Path
HOME=Path.home();CONFIG=HOME/'.config/nimbo/telegram.json';R=Path(os.environ.get('XDG_RUNTIME_DIR',f'/run/user/{os.getuid()}'));STATUS=R/'nimbo-telegram.json';PAIR=R/'nimbo-telegram-pair.json';OFFSET=HOME/'.local/state/nimbo/telegram-offset.json'
import nimbo_permisos as files

def load(path,default=None):
 try:
  value=json.loads(path.read_text());return value if isinstance(value,dict) else ({} if default is None else default)
 except (OSError,ValueError):return {} if default is None else default

def wallet(op,token=None):
 args=['secret-tool',op]
 if op=='store':args+=['--label=Nimbo · Telegram']
 result=subprocess.run([*args,'application','nimbo','proveedor','Telegram'],input=token,text=True,capture_output=True,timeout=15)
 if op=='store' and result.returncode:raise RuntimeError('No se pudo guardar el token en el llavero')
 return result.stdout.strip()

def api(token,method,data=None,timeout=35):
 if not re.fullmatch(r'\d{5,20}:[A-Za-z0-9_-]{20,100}',token):raise ValueError('Formato de token no válido')
 request=urllib.request.Request('https://api.telegram.org/bot'+token+'/'+method,data=json.dumps(data or {}).encode(),headers={'Content-Type':'application/json'})
 try:
  with urllib.request.urlopen(request,timeout=timeout) as response:result=json.load(response)
 except urllib.error.HTTPError as error:raise RuntimeError('Telegram · HTTP '+str(error.code)) from None
 except Exception:raise RuntimeError('Telegram no responde; comprueba la conexión') from None
 if not result.get('ok'):raise RuntimeError('Telegram rechazó la operación')
 return result.get('result')

def prepare(token):
 me=api(token,'getMe')
 webhook=api(token,'getWebhookInfo')
 if webhook.get('url'):raise ValueError('Este bot tiene un webhook activo; utiliza el bot nuevo para no alterar otra integración')
 wallet('store',token);files._atomic(OFFSET,{'offset':0});files._atomic(CONFIG,{'enabled':False,'bot_username':me.get('username','')});code=secrets.token_urlsafe(12);files._atomic(PAIR,{'code':code,'expires':time.time()+300,'candidate':None})
 files._atomic(STATUS,{'state':'emparejando','username':me.get('username'),'at':time.time()})
 subprocess.run(['systemctl','--user','restart','nimbo-telegram.service'],check=True,capture_output=True,timeout=8)
 return {'code':code,'username':me.get('username'),'expires':time.time()+300}

def authorize():
 pair=load(PAIR);candidate=pair.get('candidate')
 if not candidate or time.time()>pair.get('expires',0):raise ValueError('Falta una cuenta detectada o el código ha caducado')
 config={'bot_username':load(CONFIG).get('bot_username',''),'enabled':True,'user_id':int(candidate['user_id']),'chat_id':int(candidate['chat_id']),'username':candidate.get('username',''),'name':candidate.get('name','')};files._atomic(CONFIG,config);PAIR.unlink(missing_ok=True)
 subprocess.run(['systemctl','--user','enable','--now','nimbo-telegram.service'],check=True,capture_output=True,timeout=8)
 return config

def disconnect():
 config=load(CONFIG);config['enabled']=False;files._atomic(CONFIG,config);PAIR.unlink(missing_ok=True)
 subprocess.run(['systemctl','--user','disable','--now','nimbo-telegram.service'],check=True,capture_output=True,timeout=8)
 files._atomic(STATUS,{'state':'desconectado','at':time.time()})

def send_agent(request):
 with socket.socket(socket.AF_UNIX) as conn:
  conn.settimeout(8);conn.connect(str(R/'taller-agentes.sock'));conn.sendall(json.dumps(request).encode()+b'\n');return json.loads(conn.makefile('rb').readline(65536))

def allowed(message,config):
 return bool(config.get('enabled') is True and not any(message.get(key) for key in ('forward_origin','forward_from','forward_from_chat')) and message.get('chat',{}).get('type')=='private' and message.get('from',{}).get('id')==config.get('user_id') and message.get('chat',{}).get('id')==config.get('chat_id'))

HELP='Nimbo desde Telegram\n/hermes objetivo — proyecto o encargo largo\n/pantalla objetivo — controlar aplicaciones (PC desbloqueado)\n/estado — actividad actual\n/tarea 12 — resultado de una tarea\n/cancelar ID — parar un encargo\n/si N · /no N — responder cuando un encargo te pide permiso\n/motor codex · /motor claude — con quién pienso\n/cuota — lo que te queda en Codex y Claude\n/trabajo /presentacion /ahorro /restaurar — rutinas\n/bloquear — bloquear el PC\nTambién puedes hablarme normal o escribir órdenes de los agentes: abre Chrome, estado del wifi, etc.\nEl PC debe estar encendido y conectado. No se aceptan órdenes de grupos ni de otras cuentas.'

def quota():
 import nimbo_cuotas,nimbo_cuotas_claude,nimbo_consumo
 lines=[]
 for name,key,data in (('Codex','codex',nimbo_cuotas.read()),('Claude','claude',nimbo_cuotas_claude.read())):
  rows=[f"{w['label']}: queda {w['remaining']:g} %"+(' · se renueva '+time.strftime('%d/%m %H:%M',time.localtime(w['reset'])) if w.get('reset') else '') for w in data.get('windows',[])]
  used=nimbo_consumo.summary(key);lines.append(name+'\n'+('\n'.join(rows) or 'Sin límites publicados todavía')+'\nTokens desde Nimbo: '+nimbo_consumo.short(used['5h'])+' en 5 h · '+nimbo_consumo.short(used['7d'])+' en 7 días')
 return '\n\n'.join(lines)

TALK=[]
def dispatch(text,config):
 text=text.strip()
 if len(text)>4000:raise ValueError('Encargo demasiado largo; máximo 4.000 caracteres')
 if text.split(' ',1)[0] in ('/start','/ayuda','/help'):return HELP,None
 if text=='/estado':
  from nimbo_largo import list_jobs
  jobs=list_jobs()[:5];return '\n'.join(job['id']+' · '+job['status']+' · '+job.get('last','') for job in jobs) or 'No hay encargos Hermes registrados.',None
 answer=re.fullmatch(r'/(si|sí|no)\s+#?(\d+)',text,re.I)
 if answer:
  from nimbo_largo import reply_task
  return reply_task(int(answer[2]),answer[1].casefold()!='no') or 'Esa tarea no está esperando permiso.',None
 if text.split(' ',1)[0]=='/motor':
  import nimbo_routing
  wanted=text[6:].strip().casefold()
  if wanted in ('codex','claude'):
   done=subprocess.run(['qdbus6','org.nimbo.Centro','/Centro','org.nimbo.Centro.Brain',wanted],capture_output=True,timeout=5)
   if done.returncode:nimbo_routing.select(wanted)
   return 'Ahora pienso con '+nimbo_routing.label(wanted)+'.',None
  return 'Ahora mismo pienso con '+nimbo_routing.label(nimbo_routing.selected())+'. Cámbialo con /motor codex o /motor claude.',None
 if text=='/cuota':return quota(),None
 if text.startswith('/tarea '):
  number=int(text.split()[1]);result=send_agent({'task':number});return result.get('message','Sin resultado'),None
 if text.startswith('/cancelar '):
  from nimbo_largo import cancel
  value=text.split()[1]
  if value.isdigit():
   from nimbo_largo import list_jobs
   job=next((job for job in list_jobs() if job.get('task')==int(value)),None)
   if job:value=job['id']
  return cancel(value),None
 routines={'/trabajo':'trabajo','/presentacion':'presentacion','/ahorro':'ahorro','/restaurar':'restaurar'}
 if text in routines:
  subprocess.run(['qdbus6','org.nimbo.Centro','/Centro','org.nimbo.Centro.Routine',routines[text]],check=True,capture_output=True,timeout=5);return 'Rutina solicitada: '+routines[text],None
 if text=='/bloquear':subprocess.run(['qdbus6','org.freedesktop.ScreenSaver','/ScreenSaver','org.freedesktop.ScreenSaver.Lock'],check=True,capture_output=True,timeout=5);return 'Bloqueo solicitado.',None
 if text.startswith('/hermes '):text='encargo largo: '+text[8:]
 if text.startswith('/pantalla '):text='controla pantalla: '+text[10:]
 result=send_agent({'text':text,'source':'telegram','window':'no-context'})
 if not result.get('handled',True) and not text.startswith('/'):
  # No es una orden: se conversa con el motor elegido, dentro del servicio de agentes.
  result=send_agent({'chat':text,'history':TALK[-8:]});match=re.match(r'Tarea (\d+)',result.get('message',''))
  if match:
   TALK.append({'role':'user','content':text});del TALK[:-12];CHATS.add(int(match[1]));return '',int(match[1])
 message=result.get('message') or 'Orden no reconocida. Usa /hermes para un encargo largo o /ayuda.'
 match=re.search(r'(?:tarea|Tarea)\s+(\d+)',message)
 return message,int(match[1]) if match else None

CHATS=set();ASKED={}
def serve():
 token=wallet('lookup')
 if not token:raise RuntimeError('Falta configurar el bot en Centro → Encargos avanzados → Telegram')
 offset=int(load(OFFSET).get('offset',0));pending={};welcome=False;failures=0
 def send(config,text):
  # Solo a la cuenta autorizada localmente, nunca al remitente de una petición desconocida.
  for start in range(0,min(len(text),7500),3800):api(token,'sendMessage',{'chat_id':config['chat_id'],'text':text[start:start+3800]})
 while True:
  config=load(CONFIG);pair=load(PAIR)
  if not config.get('enabled') and time.time()>pair.get('expires',0):return
  try:
   if config.get('enabled') and not welcome:send(config,'Nimbo conectado a este PC. '+HELP);welcome=True
   updates=api(token,'getUpdates',{'offset':offset,'timeout':10,'allowed_updates':['message']},timeout=18);failures=0
   for update in updates:
    offset=max(offset,int(update['update_id'])+1);files._atomic(OFFSET,{'offset':offset});message=update.get('message',{});text=message.get('text','')
    if not allowed(message,config):
     # Un código solo descubre la cuenta; no concede control hasta la aprobación en Nimbo.
     if message.get('chat',{}).get('type')=='private' and pair.get('code') and time.time()<pair.get('expires',0) and secrets.compare_digest(text.strip(),'/vincular '+pair['code']):
      pair['candidate']={'user_id':message['from']['id'],'chat_id':message['chat']['id'],'username':message['from'].get('username',''),'name':message['from'].get('first_name','')};files._atomic(PAIR,pair)
     continue
    if not text:send(config,'De momento este puente acepta texto. Escribe /ayuda para ver las opciones.');continue
    try:
     answer,task=dispatch(text,config)
     if answer:send(config,answer)
     if task:pending[task]=time.time()
    except Exception:send(config,'No se pudo completar esa orden. Revisa Actividad de Nimbo o prueba /ayuda.')
   for task,started in list(pending.items()):
    try:
     result=send_agent({'task':task})
     if result.get('ask') and ASKED.get(task)!=result['ask']:
      ASKED[task]=result['ask'];send(config,result['ask']+'\n\n/si '+str(task)+' para permitirlo · /no '+str(task)+' para que no lo haga. Sin respuesta en 4 minutos, no se hace.')
     if result.get('done'):
      reply=result.get('message') or 'Terminada'
      if task in CHATS:CHATS.discard(task);TALK.append({'role':'assistant','content':reply})
      else:reply='Tarea '+str(task)+'\n'+reply
      send(config,reply);pending.pop(task,None);ASKED.pop(task,None)
     elif time.time()-started>2400:pending.pop(task,None)
    except Exception:pass
   files._atomic(STATUS,{'state':'conectado' if config.get('enabled') else 'emparejando','at':time.time(),'pending':list(pending)})
  except Exception:
   failures+=1;files._atomic(STATUS,{'state':'sin conexión; reintentando','at':time.time()});time.sleep(min(30,failures*3))
if __name__=='__main__':serve()
