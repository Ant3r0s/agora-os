"""Explicit local/OpenRouter selection shared by conversation and agents. Free endpoints only."""
import json,time,urllib.request,re,subprocess
from pathlib import Path
CONFIG=Path.home()/'.config/nimbo/cerebro.json'
CACHE=Path.home()/'.cache/nimbo/modelos-openrouter.json'
AUTO='cloud:auto'
def catalog(refresh=False):
 if not refresh:
  try:return json.loads(CACHE.read_text())['models']
  except (OSError,ValueError,KeyError):return []
 request=urllib.request.Request('https://openrouter.ai/api/v1/models')
 with urllib.request.urlopen(request,timeout=18) as response:data=json.load(response)['data']
 rows=[]
 for m in data:
  outputs=m.get('architecture',{}).get('output_modalities',[])
  if outputs and outputs!=['text']:continue
  pricing=m.get('pricing',{})
  if str(pricing.get('prompt')) not in ('0','0.0') or str(pricing.get('completion')) not in ('0','0.0'):continue
  if not re.fullmatch(r'[A-Za-z0-9_./:#-]{1,180}',m['id']):continue
  rows.append({'id':m['id'],'name':m.get('name',m['id']),'context':m.get('context_length',0),'parameters':m.get('supported_parameters',[])})
 rows.sort(key=lambda m:(-m['context'],m['id']))
 CACHE.parent.mkdir(parents=True,exist_ok=True);p=CACHE.with_suffix('.tmp');p.write_text(json.dumps({'at':time.time(),'models':rows}));p.replace(CACHE)
 return rows

TOOLS=re.compile(r"(?is)(?:\b(?:dime|mira|lee|lista|ens[eé][ñn]ame|mu[eé]strame|resume|revisa|busca|encuentra|ordena|abre|cu[aá]nt[oa]s?|qu[eé] (?:hay|tengo))\b.{0,90}\b(?:carpetas?|descargas|documentos|escritorio|archivos?|ficheros?|im[aá]genes|fotos|pdfs?|excel|pantalla|ventanas?|aplicaci[oó]n|proyectos?|internet|web)\b)")
def needs_tools(text):
 '''Peticiones que necesitan ver o tocar algo real del PC, aunque no empiecen por un verbo de acción.'''
 return bool(TOOLS.search(text) or re.match(r'(?is)^(?:por favor[, ]+)?(?:quiero que|necesito que|podr[ií]as|crea|haz|abre|busca|organiza|programa|monta|modifica|controla|maneja|dise[ñn]a|prepara|investiga|cambia|contin[uú]a|dale|adelante)\b',text))
QUICK=re.compile(r"(?is)^(?:(?:oye[, ]+)?nimbo[, ]+)?(?:confirm[ao]|autoriz[ao]|cancel[ao]|mis rutinas|parte de nimbo|estado (?:del wifi|de agentes)|hermes|encargo (?:largo|avanzado)|controla (?:la )?pantalla|calendario editorial|[uú]ltimos proyectos|volumen|silencia|pausa|bloquea|(?:sube|baja) (?:el |la )?(?:volumen|brillo|m[uú]sica)|(?:abre|pon)\s+[^,.;\n]{2,40}$)")
def quick(text):
 '''Órdenes exactas que Ágora resuelve al momento, sin gastar motor. Lo demás es para la conversación.'''
 return len(text)<=160 or bool(re.match(r'(?is)^(?:hermes|encargo (?:largo|avanzado)|controla (?:la )?pantalla)\b',text)) if QUICK.match(text.strip()) else False
def full_session(route):
 '''Codex y Claude trabajan con sesión completa si los permisos de Ágora lo permiten.'''
 if route=='local':return True
 if not (route=='codex' or str(route).startswith('claude')):return False
 from nimbo_agente import available
 return available()
def offer_job(engine,client,messages,route):
 '''Ofrece al modelo la única herramienta de la conversación: poner en marcha un encargo. Devuelve True si ya respondió.'''
 from nimbo_permisos import policy
 tools=[{'type':'function','function':{'name':'nimbo_encargo','description':'Poner en marcha un encargo real. Úsala cuando haga falta leer carpetas o archivos del PC, consultar la web, crear algo o manejar aplicaciones. No la uses para charlar ni para explicar capacidades.','parameters':{'type':'object','properties':{'goal':{'type':'string'},'mode':{'type':'string','enum':['proyecto','pantalla']},'project':{'type':'string','description':'Nombre exacto de una carpeta existente de Proyectos si se está iterando; vacío si no'}},'required':['goal','mode','project']}}}]
 if policy()['archivos']:
  from nimbo_largo import list_jobs
  projects=[{'nombre':Path(job['project']).name,'objetivo':job.get('goal','')[:120]} for job in list_jobs()[:6] if job.get('project')]
  messages=messages[:1]+[{'role':'system','content':'Proyectos recientes para iterar si el usuario lo pide: '+json.dumps(projects,ensure_ascii=False)}]+messages[1:]
 reply=client.completion({'messages':messages,'tools':tools})['choices'][0]['message'];calls=reply.get('tool_calls') or []
 if calls:
  from assistant import send_agent
  spec=json.loads(calls[0]['function']['arguments']);spec['screen']=getattr(engine,'origin','');queued=send_agent({'integration':spec,'model':route})
  yield queued.get('message','No se pudo poner en cola el encargo')+' Puedes seguir hablando conmigo mientras trabaja; lo verás en la ciudad.';return True
 if reply.get('content'):yield reply['content'];return True
 return False
def label(route):
 '''Nombre corto del motor elegido para los textos de la interfaz.'''
 return 'Claude' if str(route).startswith('claude') else 'Codex' if route=='codex' else 'IA local' if route=='local' else 'OpenRouter'
def choices():
 from nimbo_claude import LABELS
 return [('Codex · tu cuenta ChatGPT','codex')]+[(name,key) for key,name in LABELS.items()]+[('OpenRouter · automático gratis',AUTO)]+[(m['name']+' · gratis','cloud:OpenRouter:'+m['id']) for m in catalog() if not m['id'].startswith('scaledown/toolcall')]
def valid(choice):return choice in {v for _,v in choices()}
def selected():
 try:
  value=json.loads(CONFIG.read_text())['model']
  return value if valid(value) else 'codex'
 except (OSError,ValueError,KeyError):return 'codex'
def desk():
 '''El motor del escritorio. La IA local solo vale aquí: Telegram, encargos y rutinas siguen con selected().'''
 try:return 'local' if json.loads(CONFIG.read_text()).get('local') else selected()
 except (OSError,ValueError,AttributeError):return selected()
def heavy(route):
 '''Para lo que la IA local no puede hacer: el último motor grande que se eligió.'''
 return selected() if route=='local' else route
def select(choice):
 if choice=='local':
  CONFIG.parent.mkdir(parents=True,exist_ok=True);p=CONFIG.with_suffix('.tmp');p.write_text(json.dumps({'model':selected(),'local':True}));p.replace(CONFIG);return
 if not valid(choice):raise ValueError('Modelo no disponible en el catálogo actual')
 CONFIG.parent.mkdir(parents=True,exist_ok=True);p=CONFIG.with_suffix('.tmp');p.write_text(json.dumps({'model':choice}));p.replace(CONFIG)
def cloud_request(choice,parameters):
 from nimbo_permisos import require
 require('nube','Conversación / plan OpenRouter')
 from nube import wallet
 if not valid(choice) or not choice.startswith('cloud:'):raise ValueError('Selección OpenRouter no válida')
 key=wallet('OpenRouter','lookup')
 if not key:raise ValueError('Configura tu clave en Conexiones → Potencia externa')
 model='openrouter/free' if choice==AUTO else choice.split(':',2)[2]
 payload={k:v for k,v in parameters.items() if k in ('messages','temperature','max_tokens','stream','response_format','seed','tools','tool_choice','parallel_tool_calls')}
 payload['reasoning']={'effort':'medium' if payload.get('response_format') else 'low','exclude':True}
 if payload.get('response_format'):payload['max_tokens']=max(payload.get('max_tokens',0),4096)
 payload.update(model=model,provider={'data_collection':'deny','max_price':{'prompt':0,'completion':0,'request':0}})
 if choice==AUTO:
  import rendimiento
  available={m['id'] for m in catalog()}
  candidates=[m for m in ['z-ai/glm-5.3:free','prime-intellect/intellect-4:free','nvidia/nemotron-3-ultra-550b-a55b:free'] if m in available]
  from nube import task_kind
  kind=task_kind(str(parameters.get('messages',[])))
  payload.pop('model');payload['models']=rendimiento.ranking(kind,candidates)[:2]+['openrouter/free'];payload['route']='fallback'
 return urllib.request.Request('https://openrouter.ai/api/v1/chat/completions',data=json.dumps(payload).encode(),headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'})
def make_engine(signals,choice=None):
 from assistant import Engine
 e=Engine(signals);choice=choice or selected();choice=choice if choice=='codex' or str(choice).startswith(('cloud:','claude')) and valid(choice) else 'codex';e.route=choice
 if choice.startswith('cloud:'):
  e.permission_cloud=True
  def load(_):e.size='codex';e.signals.status.emit('OpenRouter · '+('automático gratis' if choice==AUTO else choice.split(':',2)[2]))
  e.load_model=load;e.request=lambda parameters:cloud_request(choice,parameters)
 elif choice.startswith('claude'):e.permission_cloud=True
 return e

def release_ram():
 import psutil
 return {'ready':True,'remote':True,'label':label(selected())+' bajo demanda · sin modelos LLM locales','released_mib':0,'available_mib':round(psutil.virtual_memory().available/2**20)}

def cloud_answer(engine,text,choice):
 import rendimiento
 from nimbo_visuales import VISUAL_PROMPT
 messages=[{'role':'system','content':'Eres Ágora. Responde en español. Los encargos ejecutables pasan por los agentes; no afirmes haber ejecutado acciones sin su resultado.'+VISUAL_PROMPT}]+rendimiento.history_messages(engine.history)+[{'role':'user','content':text}]
 request=cloud_request(choice,{'messages':messages,'max_tokens':3000,'temperature':.2,'stream':True})
 engine.signals.status.emit('OpenRouter · conectando…');model='';parts=[];start=time.monotonic()
 try:
  with urllib.request.urlopen(request,timeout=90) as response:
   for line in response:
    from nimbo_permisos import require
    require('nube','Respuesta externa en curso')
    engine.check()
    if not line.startswith(b'data:') or b'[DONE]' in line:continue
    data=json.loads(line[5:])
    if data.get('error'):raise ValueError('OpenRouter no pudo completar la respuesta')
    if data.get('model') and data['model']!=model:model=data['model'];engine.signals.status.emit('OpenRouter · '+model)
    choices=data.get('choices',[])
    piece=choices[0].get('delta',{}).get('content','') if choices else ''
    if piece:parts.append(piece);yield piece
    if choices and choices[0].get('finish_reason')=='length':yield '\n[OpenRouter alcanzó el límite de respuesta]'
  if not parts:raise ValueError('OpenRouter devolvió una respuesta vacía')
  rendimiento.record(model or choice,'general',True,time.monotonic()-start);engine.last_cloud_id=getattr(rendimiento.CURRENT,'last',None)
 except urllib.error.HTTPError as error:
  raise ValueError(f'OpenRouter · HTTP {error.code}: revisa cuota, privacidad o disponibilidad del modelo') from None
