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

def choices():return [('Codex · tu cuenta ChatGPT','codex'),('OpenRouter · automático gratis',AUTO)]+[(m['name']+' · gratis','cloud:OpenRouter:'+m['id']) for m in catalog() if not m['id'].startswith('scaledown/toolcall')]
def valid(choice):return choice in {v for _,v in choices()}
def selected():
 try:
  value=json.loads(CONFIG.read_text())['model']
  return value if valid(value) else 'codex'
 except (OSError,ValueError,KeyError):return 'codex'
def select(choice):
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
 e=Engine(signals);choice=choice or selected();choice=choice if choice=='codex' or str(choice).startswith('cloud:') else 'codex';e.route=choice
 if choice.startswith('cloud:'):
  e.permission_cloud=True
  def load(_):e.size='codex';e.signals.status.emit('OpenRouter · '+('automático gratis' if choice==AUTO else choice.split(':',2)[2]))
  e.load_model=load;e.request=lambda parameters:cloud_request(choice,parameters)
 return e

def release_ram():
 import psutil
 return {'ready':True,'remote':True,'label':'Codex bajo demanda · sin modelos LLM locales','released_mib':0,'available_mib':round(psutil.virtual_memory().available/2**20)}

def cloud_answer(engine,text,choice):
 import rendimiento
 from nimbo_visuales import VISUAL_PROMPT
 messages=[{'role':'system','content':'Eres Nimbo. Responde en español. Los encargos ejecutables pasan por los agentes; no afirmes haber ejecutado acciones sin su resultado.'+VISUAL_PROMPT}]+rendimiento.history_messages(engine.history)+[{'role':'user','content':text}]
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
