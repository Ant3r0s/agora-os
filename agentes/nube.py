"""Consulta externa explícita. No lee chats, memoria, documentos ni credenciales de otras aplicaciones."""
import json,re,sys,subprocess,threading,os,urllib.request,time
import rendimiento
from pathlib import Path
from PyQt6.QtWidgets import (QApplication,QWidget,QLabel,QLineEdit,QComboBox,QVBoxLayout,QHBoxLayout,QPushButton,QPlainTextEdit,QMessageBox,QCheckBox)
from PyQt6.QtCore import Qt,pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtCore import QUrl
from planificador import PLAN_PROMPT,commands_from_plan
MODELS=[('OpenRouter','z-ai/glm-5.3:free'),('OpenRouter','google/gemma-4-31b-it:free'),('OpenRouter','openrouter/free'),('Groq','openai/gpt-oss-120b')]
HOSTS={'OpenRouter':'https://openrouter.ai/api/v1/chat/completions','Groq':'https://api.groq.com/openai/v1/chat/completions'}
KEYS={'OpenRouter':'https://openrouter.ai/settings/keys','Groq':'https://console.groq.com/keys'}
SYSTEM=('Eres Nimbo, el asistente del Taller de David. Esta consulta llega aquí porque Nimbo ya comprobó '
        'que no es una orden reconocida para sus agentes locales (gráficas, esquemas, informes, imágenes o '
        'vídeos vectoriales, proyectos de código, publicaciones, etc.). Si el usuario pedía uno de esos '
        'entregables, no digas que no puedes generarlo: dile que lo pida con «crea un/una [gráfica/esquema/'
        'informe/imagen/vídeo] de…» para que lo recoja el agente correspondiente. Responde en español, breve y natural.')
# Muchos modelos "gratis" de OpenRouter solo responden si aceptas compartir datos para entrenamiento
# (ver openrouter.ai/settings/privacy); con esa opción desactivada, estos son los que de verdad funcionan.
PREFERENCE={'codigo':['z-ai/glm-5.3:free','google/gemma-4-31b-it:free','openrouter/free'],
    'razonamiento':['z-ai/glm-5.3:free','google/gemma-4-31b-it:free','openrouter/free'],
    'general':['google/gemma-4-31b-it:free','z-ai/glm-5.3:free','openrouter/free']}
def key_status(key,timeout=(6,14)):
    import requests
    r=requests.Session();r.trust_env=False
    resp=r.get('https://openrouter.ai/api/v1/auth/key',headers={'Authorization':'Bearer '+key},timeout=timeout)
    if resp.status_code!=200:raise ValueError(f'No se pudo consultar la cuenta · HTTP {resp.status_code}')
    return resp.json()['data']
def free_models(key,timeout=(6,14)):
    import requests
    r=requests.Session();r.trust_env=False
    resp=r.get('https://openrouter.ai/api/v1/models',headers={'Authorization':'Bearer '+key},timeout=timeout)
    if resp.status_code!=200:raise ValueError(f'No se pudo listar modelos · HTTP {resp.status_code}')
    return [m['id'] for m in resp.json()['data'] if m['pricing']['prompt']=='0' and m['pricing']['completion']=='0']
def task_kind(text):
    if re.search(r'(?i)c[oó]digo|script|python|programa|bug|funci[oó]n|clase\b',text):return 'codigo'
    if re.search(r'(?i)por qu[eé]|explica|analiza|calcula|compara|raz[oó]na',text):return 'razonamiento'
    return 'general'
def chain_for(text,key):
    available=free_models(key)
    chain=[model for model in PREFERENCE[task_kind(text)] if model in available]
    return rendimiento.ranking(task_kind(text),chain or ['openrouter/free'])
def recommend(text,key):
    kind=task_kind(text);chain=chain_for(text,key)
    return 'OpenRouter',chain[0],f'elegido para {kind} · {rendimiento.score(chain[0],kind,1)[1]}'
def local_fallback(body,max_tokens=1700,history=None):
    from nimbo_codex import Client
    with Client() as client:return ''.join(client.stream(json.dumps({'historial':history or [],'peticion':body},ensure_ascii=False)))
def consult(text,plan=False,auto=True,provider='OpenRouter',key=None,pinned=None,history=None):
    """Punto de entrada único para el chat: prueba modelos gratis adecuados a la tarea y cae al motor
    local si ninguno responde (cuota, crédito o un modelo concreto caído). pinned fija un modelo exacto."""
    key=key or wallet(provider,'lookup')
    if not key:raise ValueError('No hay clave de OpenRouter guardada. Di «potencia externa» para guardarla primero.')
    chain=[pinned] if pinned else chain_for(text,key) if (auto and provider=='OpenRouter') else [MODELS[0][1] if provider=='OpenRouter' else MODELS[-1][1]]
    last=None
    # Cada candidato tiene menos margen que una consulta manual de un solo modelo: si el nivel gratis
    # va cargado, mejor saltar pronto al siguiente (o al local) que esperar el límite completo tres veces.
    per_attempt=(8,45) if len(chain)>1 else (8,115)
    for model in chain:
        begin=time.monotonic()
        try:
            name,answer=request(provider,model,text,key,plan,timeout=per_attempt,history=history)
            return answer,f'Respondido por {name} · {time.monotonic()-begin:.1f} s · {rendimiento.score(model,task_kind(text),1)[1]}.'
        except ValueError as e:
            last=e
    if plan:raise last or ValueError('No hay modelos gratis disponibles ahora mismo.')
    return local_fallback(text,history=history),'Ningún modelo gratis de la nube respondió ahora mismo. Respondido por Codex.'
def report(provider='OpenRouter',key=None):
    key=key or wallet(provider,'lookup')
    if not key:return 'No hay clave guardada para '+provider+'. Abre Potencia externa y guárdala en el llavero.'
    if provider!='OpenRouter':return provider+' no publica un estado de cuota consultable. Pruébalo con un envío para comprobarlo.'
    try:
        data=key_status(key);available=free_models(key)
    except Exception as e:return 'No se pudo consultar OpenRouter: '+str(e)[:160]
    quota=data.get('free_model_daily_requests') or {}
    return '\n'.join([
        f'OpenRouter · cuenta {"gratuita" if data.get("is_free_tier") else "de pago"}.',
        f'Peticiones gratis hoy: {quota.get("used","?")} usadas, {quota.get("remaining","?")} restantes de {quota.get("limit","?")}.',
        f'Modelos gratis visibles ahora: {len(available)}.',
        'Tokens restantes: el proveedor no ofrece un saldo global de tokens gratis.',
        rendimiento.report(),
    ])
def wallet(provider,op,secret=None):
    cmd=['/usr/bin/secret-tool',op]
    if op=='store':cmd+=['--label=Nimbo · '+provider]
    r=subprocess.run(cmd+['application','nimbo','proveedor',provider],input=secret,text=True,capture_output=True,timeout=22)
    if op=='store' and r.returncode:raise ValueError('No se pudo guardar en el llavero.')
    return r.stdout.strip()
def request(provider,model,body,key,planning=False,post=None,timeout=(8,115),history=None):
    started=time.monotonic()
    try:return _request(provider,model,body,key,planning,post,timeout,history)
    except (ValueError,KeyError,TypeError) as error:
        rendimiento.record(model,task_kind(body),False,time.monotonic()-started,why=str(error)[:45])
        raise ValueError(str(error)) from None

def _request(provider,model,body,key,planning=False,post=None,timeout=(8,115),history=None):
    from nimbo_permisos import require
    require('nube','Consulta externa')
    began=time.monotonic()
    import requests
    if (provider,model) not in MODELS or not key or not 1<=len(body)<=8500:raise ValueError('Revisa el modelo, la clave y la longitud.')
    messages=[{'role':'user','content':body}] if planning else [{'role':'system','content':SYSTEM}]+rendimiento.history_messages(history)+[{'role':'user','content':body}]
    data=dict(model=model,messages=messages,temperature=.2)
    if provider=='OpenRouter':
        data.update(max_tokens=2100,provider={'data_collection':'deny','max_price':{'prompt':0,'completion':0,'request':0}})
    else:data.update(max_completion_tokens=2100,reasoning_effort='medium')
    if planning:data['response_format']={'type':'json_object'}
    if post is None:
        session=requests.Session();session.trust_env=False;post=session.post
    try:
        r=post(HOSTS[provider],headers={'Authorization':'Bearer '+key},json=data,timeout=timeout,allow_redirects=False)
    except requests.exceptions.RequestException:
        raise ValueError(f'{model} no respondió a tiempo. Sin reenvío ni cambio de proveedor.')
    if r.status_code!=200:
        msg={401:'Clave no válida',403:'Acceso no disponible',402:'Se requiere crédito',429:'Cuota agotada',404:'Modelo o ruta privada no disponible'}.get(r.status_code,'Consulta rechazada')
        raise ValueError(f'{msg} · HTTP {r.status_code}. Sin reenvío ni cambio de proveedor.')
    result=r.json()
    if not result.get('choices'):raise ValueError('Respuesta vacía. No se reenvió.')
    choice=result['choices'][0]
    content=choice['message'].get('content')
    if not isinstance(content,str) or not content.strip():raise ValueError('El proveedor no devolvió texto.')
    if choice.get('finish_reason')=='length':
        if planning:raise ValueError('El plan se cortó. No se ejecutó nada.')
        content+='\n[Respuesta truncada por el proveedor]'
    usage=result.get('usage',{})
    quality=.35 if choice.get('finish_reason')=='length' else .7
    if planning:
        try:commands_from_plan(json.loads(content));quality=1
        except Exception:quality=0
    rendimiento.record(model,task_kind(body),quality>0,time.monotonic()-began,usage.get('total_tokens',0),usage.get('cost') or 0,quality,choice.get('finish_reason') or '')
    return str(result.get('model') or model)[:100],content[:24000]
class Cloud(QWidget):
    ready=pyqtSignal(object)
    def __init__(self,goal=''):
        super().__init__()
        self.setWindowTitle('Nimbo · Potencia externa');self.resize(720,580)
        self.setStyleSheet('QWidget{background:#f1f7ff;color:#19314f;font:14px "Noto Sans"} QLineEdit,QPlainTextEdit,QComboBox,QPushButton{background:white;border:1px solid #c1d5e8;border-radius:9px;padding:7px} QPushButton:hover{background:#dcecff} QPushButton#main{background:#354fb8;color:white;font-weight:bold} QPushButton:disabled{color:#8e9ba8}')
        box=QVBoxLayout(self);box.setContentsMargins(18,16,18,16)
        def row():
            h=QHBoxLayout();box.addLayout(h);return h
        def button(h,title,fn):
            b=QPushButton(title);b.clicked.connect(fn);h.addWidget(b);return b
        head=row();title=QLabel('Potencia externa');title.setStyleSheet('font-size:21px;font-weight:bold');head.addWidget(title,1)
        self.model=QComboBox()
        for p,m in MODELS:self.model.addItem(p+'  /  '+m)
        head.addWidget(self.model)
        self.notice=QLabel();self.notice.setWordWrap(True);box.addWidget(self.notice)
        self.key=QLineEdit();self.key.setEchoMode(QLineEdit.EchoMode.Password);self.key.setPlaceholderText('Clave de API · vacío para usar el llavero de Nimbo')
        keyrow=row();keyrow.addWidget(self.key)
        button(keyrow,'Obtener clave',lambda:QDesktopServices.openUrl(QUrl(KEYS[self.provider()])))
        button(keyrow,'Olvidar clave',self.forget)
        opts=row();self.persist=QCheckBox('Guardar en el llavero');opts.addWidget(self.persist)
        self.plan=QCheckBox('Proponer pasos para los agentes');opts.addWidget(self.plan)
        self.auto=QCheckBox('Elegir el modelo gratis automáticamente según la tarea');opts.addWidget(self.auto)
        self.input=QPlainTextEdit();self.input.setPlaceholderText('Solo se enviará el texto que revises. Evita información confidencial.');self.input.setPlainText(goal);box.addWidget(self.input,2)
        bar=row();self.send=button(bar,'Revisar envío',self.review);self.send.setObjectName('main')
        self.transfer=button(bar,'Revisar plan en Nimbo',self.queue);self.transfer.setEnabled(False)
        button(bar,'Comprobar estado',self.ping)
        self.output=QPlainTextEdit();self.output.setReadOnly(True);self.output.setPlaceholderText('El resultado queda aquí. No se ejecuta como código.');box.addWidget(self.output,3)
        self.status=QLabel('Local por defecto · ninguna conexión iniciada');self.status.setWordWrap(True);self.status.setTextFormat(Qt.TextFormat.PlainText);box.addWidget(self.status)
        self.model.currentIndexChanged.connect(self.changed);self.ready.connect(self.finish)
        self.input.textChanged.connect(self.invalidate);self.plan.toggled.connect(self.invalidate);self.changed()
    def invalidate(self,*_):
        self.commands=None;self.transfer.setEnabled(False)
    def provider(self):return MODELS[self.model.currentIndex()][0]
    def changed(self,*_):
        self.key.clear();self.invalidate()
        self.notice.setText('OpenRouter · solo rutas de precio cero. Puede intervenir otro proveedor. No se adjuntan memoria, archivos ni historial.' if self.provider()=='OpenRouter' else 'Groq · usa una cuenta Free. Si tienes facturación activa puede haber cargos. Nimbo no conoce tu tarifa.')
    def forget(self):
        self.key.clear()
        try:wallet(self.provider(),'clear');self.status.setText('Clave retirada o inexistente.')
        except Exception:self.status.setText('No se pudo acceder al llavero.')
    def review(self):
        self.invalidate()
        p,m=MODELS[self.model.currentIndex()];auto=self.auto.isChecked() and p=='OpenRouter'
        q=self.input.toPlainText().strip();plan=self.plan.isChecked()
        if not q or len(q)>4800 or re.search(r'(?i)sk-[a-z0-9_-]{12}|gsk_[a-z0-9]{10}|bearer\s+\S+|(?:contrase[ñn]a|api[_ ]?key|token)\s*[:=]',q):
            self.status.setText('Escribe hasta 4800 caracteres y retira claves o contraseñas.');return
        body=(PLAN_PROMPT+'\nDevuelve solo JSON. Encargo del usuario:\n' if plan else '')+q
        ask=QMessageBox(self);ask.setWindowTitle('Autorizar una consulta')
        ask.setTextFormat(Qt.TextFormat.PlainText)
        intro=f'¿Enviar una sola vez a {p}, eligiendo el modelo gratis más adecuado para la tarea?' if auto else f'¿Enviar una sola vez a {p} · {m}?'
        ask.setText(intro+'\n'+self.notice.text()+'\n\n'+body[:390]+('…\nAbre los detalles para revisar el texto completo.' if len(body)>390 else ''))
        ask.setDetailedText(body);ask.setStandardButtons(QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.Cancel);ask.setDefaultButton(QMessageBox.StandardButton.Cancel)
        if ask.exec()!=QMessageBox.StandardButton.Yes:return
        key=self.key.text().strip();store=self.persist.isChecked();self.key.clear()
        self.setEnabled(False);self.output.clear();self.status.setText('Esperando al proveedor…')
        def work():
            nonlocal p,m
            try:
                secret=key or wallet(p,'lookup')
                if not secret:raise ValueError('Falta la clave. Pulsa Obtener clave y pégala en el campo protegido.')
                chain=chain_for(q,secret) if auto else [m]
                per_attempt=(8,45) if len(chain)>1 else (8,115)
                last=None;name=answer=None
                for candidate in chain:
                    try:name,answer=request(p,candidate,body,secret,plan,timeout=per_attempt);m=candidate;break
                    except ValueError as e:last=e
                if answer is not None:
                    note='Respondió '+name+(f' · elegido para esta tarea' if auto else '')
                elif plan:raise last
                else:
                    answer=local_fallback(body);note='Ningún modelo gratis respondió. Respondió Codex.'
                if key and store:
                    try:wallet(p,'store',key)
                    except Exception:note+=' · no se guardó la clave'
                commands=None
                if plan:
                    try:commands=commands_from_plan(json.loads(answer))
                    except Exception:note+=' · plan no válido, solo lectura'
                self.ready.emit((note,answer,commands))
            except Exception as e:self.ready.emit((str(e)[:190] if type(e)==ValueError else 'Error de red o del llavero. Sin reintento automático.','',None))
        threading.Thread(target=work,daemon=True).start()
    def ping(self):
        p=self.provider();key=self.key.text().strip()
        self.status.setText('Consultando estado…')
        def work():
            try:
                secret=key or wallet(p,'lookup')
                if not secret:raise ValueError('Falta la clave guardada en el llavero.')
                self.ready.emit(('Estado consultado',report(p,secret),None))
            except Exception as e:self.ready.emit((str(e)[:190] if type(e)==ValueError else 'No se pudo consultar el estado.','',None))
        threading.Thread(target=work,daemon=True).start()
    def finish(self,item):
        note,output,self.commands=item;self.status.setText(note);self.output.setPlainText('\n'.join(self.commands) if self.commands else output)
        self.setEnabled(True);self.transfer.setEnabled(bool(self.commands))
    def queue(self):
        if not self.commands:return
        from assistant import send_agent
        try:
            r=send_agent({'plan':self.commands})
            self.output.setPlainText(r['message']+'\n\nConfirma por número en Nimbo solo si reconoces todos los pasos.')
            self.invalidate()
        except Exception:self.status.setText('No se pudo conectar con los agentes.')
if __name__=='__main__':
    if '--estado' in sys.argv:
        print(report())
    else:
        app=QApplication([])
        sys.path.insert(0,str(Path.home()/'.local/share/nimbo-centro'))
        from estilo import install as nimbo_style
        nimbo_style(app)
        win=Cloud(sys.stdin.readline(6000).strip() if '--texto' in sys.argv else '');win.show();app.exec()
