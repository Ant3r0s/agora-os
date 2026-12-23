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

HELP='Nimbo desde Telegram\nEscríbeme lo que necesites: trabajo en tu PC con herramientas reales y te pido permiso con botones.\n/nueva — empezar otra conversación · /parar — detener la actual · /deshacer — devolver los archivos del último cambio\n/parte — agenda, correo importante y PC, solo cuando lo pides\n/programadas · /memoria — lo que hago solo y lo que recuerdo\n/panel — todos los botones: motor, encargos, especialistas, PC, sonido, aplicaciones, rutinas, permisos, captura y energía\n/hermes objetivo — proyecto o encargo largo\n/pantalla objetivo — controlar aplicaciones (PC desbloqueado)\n/estado — actividad actual\n/tarea 12 — resultado de una tarea\n/cancelar ID — parar un encargo\n/si N · /no N — responder cuando un encargo te pide permiso\n/codex · /claude — con quién pienso\n/cuota — lo que te queda en Codex y Claude\n/trabajo /presentacion /ahorro /restaurar — rutinas\n/bloquear — bloquear el PC\nTambién puedes hablarme normal, mandarme notas de voz o fotos, o escribir órdenes de los agentes: abre Chrome, estado del wifi, etc.\nEl PC debe estar encendido y conectado. No se aceptan órdenes de grupos ni de otras cuentas.'

def quota():
 import nimbo_cuotas,nimbo_cuotas_claude,nimbo_consumo
 lines=[]
 for name,key,data in (('Codex','codex',nimbo_cuotas.read()),('Claude','claude',nimbo_cuotas_claude.read())):
  rows=[f"{w['label']}: queda {w['remaining']:g} %"+(' · se renueva '+time.strftime('%d/%m %H:%M',time.localtime(w['reset'])) if w.get('reset') else '') for w in data.get('windows',[])]
  used=nimbo_consumo.summary(key);lines.append(name+'\n'+('\n'.join(rows) or 'Sin límites publicados todavía')+'\nTokens desde Nimbo: '+nimbo_consumo.short(used['5h'])+' en 5 h · '+nimbo_consumo.short(used['7d'])+' en 7 días')
 return '\n\n'.join(lines)

TALK=[]
def talk(text,slot='telegram'):
 '''Conversación con el motor elegido, dentro del servicio de agentes. Con Codex y Claude es una sesión completa.'''
 result=send_agent({'chat':text,'history':TALK[-8:],'slot':slot});match=re.match(r'Tarea (\d+)',result.get('message',''))
 if match:
  TALK.append({'role':'user','content':text});del TALK[:-12];CHATS.add(int(match[1]));return '',int(match[1])
 return result.get('message') or 'No pude empezar la conversación.',None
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
   from nimbo_telegram_panel import set_engine
   set_engine(wanted)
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
 from nimbo_routing import full_session,quick,selected
 if not text.startswith('/') and full_session(selected()) and not quick(text):return talk(text)
 result=send_agent({'text':text,'source':'telegram','window':'no-context'})
 if not result.get('handled',True) and not text.startswith('/'):return talk(text)
 message=result.get('message') or 'Orden no reconocida. Usa /hermes para un encargo largo o /ayuda.'
 match=re.search(r'(?:tarea|Tarea)\s+(\d+)',message)
 return message,int(match[1]) if match else None

CHATS=set();NOTICED=set();SPECIALIST={}
def upload(token,method,config,field,path,caption=''):
 """Envío de un archivo por multipart, solo al chat autorizado."""
 mark='nimbo'+secrets.token_hex(12);name=re.sub(r'[^\w. -]','_',Path(path).name)
 parts=b''.join(f'--{mark}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k,v in (('chat_id',config['chat_id']),('caption',caption[:900])))
 body=parts+f'--{mark}\r\nContent-Disposition: form-data; name="{field}"; filename="{name}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode()+Path(path).read_bytes()+f'\r\n--{mark}--\r\n'.encode()
 request=urllib.request.Request('https://api.telegram.org/bot'+token+'/'+method,data=body,headers={'Content-Type':'multipart/form-data; boundary='+mark})
 try:
  with urllib.request.urlopen(request,timeout=120) as response:ok=json.load(response).get('ok')
 except Exception:ok=False          # el error original incluye la dirección con el token: no se propaga
 if not ok:raise RuntimeError('Telegram no aceptó el archivo') from None

def download(token,file_id,suffix):
 info=api(token,'getFile',{'file_id':file_id})
 if int(info.get('file_size') or 0)>19_000_000:raise RuntimeError('El archivo es demasiado grande')
 target=R/('nimbo-telegram-'+secrets.token_hex(8)+suffix)
 try:
  with urllib.request.urlopen('https://api.telegram.org/file/bot'+token+'/'+info['file_path'],timeout=60) as response:data=response.read(20_000_001)
 except Exception:raise RuntimeError('No pude descargar el archivo de Telegram') from None
 target.write_bytes(data);target.chmod(0o600);return target

class Bot:
 def __init__(self,token):
  import concurrent.futures
  self.token=token;self.pending={};self.pool=concurrent.futures.ThreadPoolExecutor(2);self.work=[]
 def send(self,config,text,rows=()):
  # Solo a la cuenta autorizada localmente, nunca al remitente de una petición desconocida.
  import nimbo_telegram_panel as ui
  text=(text or '…')[:7500];cuts=range(0,len(text),3800)
  for start in cuts:
   data={'chat_id':config['chat_id'],'text':text[start:start+3800]}
   if rows and start==cuts[-1]:data['reply_markup']=ui.keyboard(rows)
   api(self.token,'sendMessage',data)
 def show(self,config,card,edit=None):
  import nimbo_telegram_panel as ui
  if edit and not card.files and len(card.text)<=3800:
   try:api(self.token,'editMessageText',{'chat_id':config['chat_id'],'message_id':edit,'text':card.text,'reply_markup':ui.keyboard(card.rows)});return
   except RuntimeError as error:
    if 'HTTP 400' in str(error):return     # el contenido no ha cambiado
    raise
  if card.files:
   for path in card.files:
    shot=path.name.startswith('nimbo-telegram-')
    try:upload(self.token,'sendDocument',config,'document',path,card.text if shot else '')
    finally:
     if shot:path.unlink(missing_ok=True)
   if not shot:self.send(config,card.text)
   return
  self.send(config,card.text,card.rows)
 def later(self,config,fn):
  """Lo lento va aparte: el bot sigue atendiendo botones mientras tanto."""
  self.work.append((config,self.pool.submit(fn)))
 def text(self,config,text):
  import nimbo_telegram_panel as ui
  first=text.split(' ',1)[0].split('@')[0].casefold()
  if first=='/motor' and not text[6:].strip():return self.show(config,ui.engine())
  if first=='/nueva':
   from nimbo_agente import create
   slot=SPECIALIST.get('key') or 'telegram';create(slot);TALK.clear();return self.send(config,'Conversación nueva. La anterior queda guardada en Nimbo.')
  if first=='/deshacer':
   from nimbo_agente import undo_last
   slot=(SPECIALIST.get('key') if SPECIALIST.get('until',0)>time.time() else '') or 'telegram'
   try:return self.send(config,'↩ '+undo_last(slot))
   except ValueError as error:return self.send(config,str(error))
  if first=='/parte':
   import nimbo_parte
   result=send_agent({'chat':'Dame el parte del día','context':nimbo_parte.prompt()+'\n\n'+nimbo_parte.local(),'model':nimbo_parte.route()});match=re.match(r'Tarea (\d+)',result.get('message',''))
   if not match:return self.send(config,result.get('message') or 'No pude preparar el parte.')
   CHATS.add(int(match[1]));self.pending[int(match[1])]=time.time();return
  if first in ('/parar','/detener'):
   from nimbo_agente import halt
   return self.send(config,'Detenido.' if halt() else 'No hay ninguna conversación trabajando.')
  if first in ui.SHORTCUTS:SPECIALIST.clear();return self.button(config,ui.SHORTCUTS[first])
  if SPECIALIST.get('until',0)>time.time() and not text.startswith('/'):
   key=SPECIALIST['key']
   from nimbo_equipo import TEAM
   from nimbo_routing import full_session,selected
   if full_session(selected()):
    # Dentro de su edificio: la conversación con él continúa hasta que sales con /panel.
    SPECIALIST['until']=time.time()+3600;answer,task=talk(text,key)
    if answer:self.send(config,answer)
    if task:self.pending[task]=time.time()
    return
   SPECIALIST.clear()
   text='/hermes '+('Crea un especialista a medida para esto: ' if key=='nuevo' else 'Con ayuda de '+TEAM[key].title+': ')+text
  answer,task=dispatch(text,config)
  if answer:self.send(config,answer)
  if task:self.pending[task]=time.time()
 def button(self,config,data,edit=None,callback=None):
  import nimbo_telegram_panel as ui
  def toast(text,alert=False):
   if callback:
    try:api(self.token,'answerCallbackQuery',{'callback_query_id':callback,'text':text[:190],'show_alert':alert})
    except RuntimeError:pass
   elif text:self.send(config,text)
  if data=='shot' or data.startswith('f:'):
   toast('Un momento…')
   return self.later(config,lambda:ui.press(data)[1])
  try:note,card=ui.press(data)
  except Exception as error:return toast(str(error) if isinstance(error,(RuntimeError,ValueError)) else 'No se pudo completar',True)
  toast(note)
  if data.startswith('e:'):SPECIALIST.update(key=data[2:],until=time.time()+600)
  elif data.startswith('v:') and not data.startswith(('v:timed','v:memory')):SPECIALIST.clear()
  if data[:2] in ('p:','w:') and edit:api(self.token,'editMessageText',{'chat_id':config['chat_id'],'message_id':edit,'text':('✅ ' if data.endswith((':1',':si',':siempre')) else '✋ ' if data.endswith((':0',':no')) else '')+note})
  elif card:self.show(config,card,edit)
 def media(self,config,message):
  """Notas de voz y fotos."""
  import nimbo_telegram_panel as ui
  voice=message.get('voice') or message.get('audio')
  if voice:
   if int(voice.get('duration') or 0)>180:return self.send(config,'La nota es muy larga; máximo 3 minutos.')
   self.send(config,'🎙 Te escucho…')
   def listen():
    file=download(self.token,voice['file_id'],'.ogg')
    try:return ('voz',ui.transcribe(file))
    finally:file.unlink(missing_ok=True)
   return self.later(config,listen)
  if message.get('photo'):
   caption=(message.get('caption') or 'Dime qué ves en esta imagen.')[:2000]
   def look():
    file=download(self.token,message['photo'][-1]['file_id'],'.jpg')
    try:result=send_agent({'chat':caption,'image':str(file),'history':TALK[-8:]})
    except Exception:file.unlink(missing_ok=True);raise
    return ('foto',caption,result)
   return self.later(config,look)
  self.send(config,'Entiendo texto, notas de voz y fotos. Escribe /panel para ver los botones.')
 def update(self,update,config,pair):
  query=update.get('callback_query')
  if query:
   # Misma regla que los mensajes: tu cuenta, en tu chat privado.
   message=query.get('message') or {}
   if allowed({'chat':message.get('chat') or {},'from':query.get('from') or {}},config):self.button(config,str(query.get('data',''))[:64],message.get('message_id'),query['id'])
   return
  message=update.get('message') or {};text=message.get('text','')
  if not allowed(message,config):
   # Un código solo descubre la cuenta; no concede control hasta la aprobación en Nimbo.
   if message.get('chat',{}).get('type')=='private' and pair.get('code') and time.time()<pair.get('expires',0) and secrets.compare_digest(text.strip().encode(),('/vincular '+pair['code']).encode()):
    pair['candidate']={'user_id':message['from']['id'],'chat_id':message['chat']['id'],'username':message['from'].get('username',''),'name':message['from'].get('first_name','')};files._atomic(PAIR,pair)
   return
  if text:self.text(config,text.strip())
  else:self.media(config,message)
 def finish_work(self):
  for item in [w for w in self.work if w[1].done()]:
   self.work.remove(item);config,job=item
   try:
    result=job.result()
    if isinstance(result,tuple) and result[0]=='voz':self.send(config,'🎙 «'+result[1]+'»');self.text(config,result[1])
    elif isinstance(result,tuple) and result[0]=='foto':
     match=re.match(r'Tarea (\d+)',result[2].get('message',''))
     if match:TALK.append({'role':'user','content':'[foto] '+result[1]});CHATS.add(int(match[1]));self.pending[int(match[1])]=time.time()
     else:self.send(config,result[2].get('message') or 'No pude mirar la foto.')
    elif result:self.show(config,result)
   except Exception as error:self.send(config,str(error)[:300] if isinstance(error,(RuntimeError,ValueError)) else 'No se pudo completar.')
 def permissions(self,config):
  """Cualquier encargo que espere permiso avisa aquí, también los lanzados desde el PC."""
  import nimbo_telegram_panel as ui
  from nimbo_largo import list_jobs,pending
  for job in list_jobs():
   ask=pending(job);key=(job['id'],ask['id']) if ask else None
   if key and key not in NOTICED:NOTICED.add(key);self.show(config,ui.permission(job,ask))
  from nimbo_agente import questions
  for row in questions():
   if row['id'] not in NOTICED:NOTICED.add(row['id']);self.show(config,ui.question(row))
 def results(self,config):
  import nimbo_telegram_panel as ui
  from nimbo_largo import list_jobs
  if self.pending:
   try:api(self.token,'sendChatAction',{'chat_id':config['chat_id'],'action':'typing'})
   except RuntimeError:pass
  for task,started in list(self.pending.items()):
   try:result=send_agent({'task':task})
   except Exception:continue
   if result.get('done'):
    self.pending.pop(task,None);reply=result.get('message') or 'Terminada'
    if task in CHATS:CHATS.discard(task);TALK.append({'role':'assistant','content':reply});del TALK[:-12];self.send(config,reply);continue
    job=next((j for j in list_jobs() if j.get('task')==task and j.get('at',0)>=started-5),None)
    if job:self.show(config,ui.job_card(job['id']))
    else:self.send(config,'Tarea '+str(task)+'\n'+reply)
   elif time.time()-started>11400:self.pending.pop(task,None)

def serve():
 import nimbo_telegram_panel as ui
 token=wallet('lookup')
 if not token:raise RuntimeError('Falta configurar el bot en Centro → Encargos avanzados → Telegram')
 offset=int(load(OFFSET).get('offset',0));bot=Bot(token);welcome=False;failures=0
 for old in R.glob('nimbo-telegram-*'):
  if old.suffix in ('.ogg','.wav','.jpg','.png'):old.unlink(missing_ok=True)
 while True:
  config=load(CONFIG);pair=load(PAIR);active=config.get('enabled') is True
  if not active and time.time()>pair.get('expires',0):return
  try:
   if active and not welcome:
    api(token,'setMyCommands',{'commands':[{'command':c,'description':d} for c,d in ui.COMMANDS]});bot.show(config,ui.panel());welcome=True
   wait=1 if bot.work else 3 if bot.pending else 8
   updates=api(token,'getUpdates',{'offset':offset,'timeout':wait,'allowed_updates':['message','callback_query']},timeout=wait+10);failures=0
   for update in updates:
    offset=max(offset,int(update['update_id'])+1);files._atomic(OFFSET,{'offset':offset})
    try:bot.update(update,config,pair)
    except Exception as error:
     if active:bot.send(config,str(error)[:300] if isinstance(error,ValueError) else 'No se pudo completar esa orden. Prueba /panel.')
   if active:bot.finish_work();bot.permissions(config);bot.results(config)
   files._atomic(STATUS,{'state':'conectado' if active else 'emparejando','at':time.time(),'pending':list(bot.pending)})
  except Exception:
   failures+=1;files._atomic(STATUS,{'state':'sin conexión; reintentando','at':time.time()});time.sleep(min(30,failures*3))
if __name__=='__main__':
 # El panel importa este módulo por su nombre: una sola copia en memoria.
 import nimbo_telegram;nimbo_telegram.serve()
