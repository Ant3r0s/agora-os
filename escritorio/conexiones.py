"""Credenciales guardadas en el llavero y verificación real por proveedor."""
import json,subprocess,datetime,urllib.parse,shutil
import requests
from PyQt6.QtWidgets import QDialog,QVBoxLayout,QLabel,QLineEdit,QComboBox,QPushButton,QMessageBox
from PyQt6.QtCore import Qt
PROVIDERS={
 'Google':('Token OAuth con acceso a Gmail y Calendar','https://developers.google.com/oauthplayground/'),
 'GitHub':('Token personal de GitHub, opcional para datos privados','https://github.com/settings/tokens'),
 'Slack':('Token del bot de tu espacio de Slack','https://api.slack.com/apps'),
 'Notion':('Token de integración de Notion','https://www.notion.so/profile/integrations'),
 'WhatsApp':('Token de WhatsApp Business y Phone Number ID','https://developers.facebook.com/apps/'),
 'OpenAI':('Clave API de OpenAI, uso facturado por proveedor','https://platform.openai.com/api-keys'),
 'Anthropic':('Clave API de Anthropic, uso facturado por proveedor','https://console.anthropic.com/settings/keys'),
 'Gemini':('Clave API de Gemini','https://aistudio.google.com/apikey')}
def secret(provider,value=None):
 args=['secret-tool','lookup' if value is None else 'store']
 if value is not None:args+=['--label=Ágora · '+provider]
 p=subprocess.run(args+['application','nimbo-centro','provider',provider],input=value,text=True,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=18)
 if value is not None and p.returncode:raise ValueError('El llavero no pudo guardar la clave.')
 return p.stdout.strip()
def api(url,key,method='get',**kw):
 s=requests.Session();s.trust_env=False
 r=s.request(method,url,headers={'Authorization':'Bearer '+key,**kw.pop('headers',{})},timeout=8,allow_redirects=False,**kw)
 if not r.ok:raise ValueError('HTTP '+str(r.status_code))
 return r.json()
def inspect():
 rows={};cal=[];mail=[];repos=[]
 def status(name,fn):
  try:rows[name]=fn()
  except Exception:rows[name]='Revisar autorización'
 google=secret('Google')
 if google:
  def inbox():
   profile=api('https://gmail.googleapis.com/gmail/v1/users/me/profile',google)
   items=api('https://gmail.googleapis.com/gmail/v1/users/me/messages?maxResults=4&q=is%3Aunread',google).get('messages',[])
   for item in items:
    data=api('https://gmail.googleapis.com/gmail/v1/users/me/messages/'+item['id']+'?format=metadata&metadataHeaders=Subject&metadataHeaders=From',google)
    headers={h['name'].lower():h['value'] for h in data.get('payload',{}).get('headers',[])}
    mail.append({'subject':headers.get('subject','Sin asunto')[:140],'from':headers.get('from','')[:100]})
   return 'Conectado · lectura'
  status('Gmail',inbox)
  def events():
   now=datetime.datetime.now(datetime.timezone.utc).isoformat()
   data=api('https://www.googleapis.com/calendar/v3/calendars/primary/events?'+urllib.parse.urlencode({'timeMin':now,'singleEvents':'true','orderBy':'startTime','maxResults':5}),google)
   for e in data.get('items',[]):cal.append({'title':e.get('summary','Sin título'),'start':e.get('start',{}).get('dateTime',e.get('start',{}).get('date',''))})
   return 'Conectado · lectura'
  status('Google Calendar',events)
 else:rows.update({'Gmail':'Autorizar cuenta','Google Calendar':'Autorizar cuenta'})
 try:
  import nimbo_claude
  for item in (nimbo_claude.check_accounts() if nimbo_claude.binary() else []):
   if item['ok'] and item['name'] in rows and rows[item['name']]=='Autorizar cuenta':rows[item['name']]='Listo · con Claude'
 except Exception:pass
 token=secret('GitHub')
 try:
  data=api('https://api.github.com/user/repos?sort=updated&per_page=5',token) if token else requests.get('https://api.github.com/users/Ant3r0s/repos?sort=updated&per_page=5',timeout=8).json()
  if not isinstance(data,list):raise ValueError()
  repos=[{'name':r['name'],'url':r['html_url'],'updated':r['updated_at'][:10]} for r in data]
  rows['GitHub']='Conectado · cuenta' if token else 'Público · Ant3r0s'
 except Exception:rows['GitHub']='Sin respuesta'
 for name in ['Slack','Notion','WhatsApp']:
  tok=secret(name)
  if not tok:rows[name]='Autorizar cuenta';continue
  if name=='Slack':status(name,lambda:('Conectado' if api('https://slack.com/api/auth.test',tok,method='post').get('ok') else 'Revisar token'))
  elif name=='Notion':status(name,lambda:('Conectado' if api('https://api.notion.com/v1/users/me',tok,headers={'Notion-Version':'2022-06-28'}).get('id') else 'Revisar token'))
  else:
   try:a=json.loads(tok)
   except Exception:a={}
   status(name,lambda:('Conectado · Business' if api('https://graph.facebook.com/v23.0/'+a['phone_id']+'?fields=display_phone_number',a['token']).get('id') else 'Revisar token'))
 for name in ['OpenAI','Anthropic','Gemini']:rows[name]='Clave guardada · sin probar' if secret(name) else 'Sin clave directa'
 return {'rows':rows,'calendar':cal,'mail':mail,'repos':repos}
class Connect(QDialog):
 def __init__(self,parent=None,provider='Google'):
  super().__init__(parent);self.setWindowTitle('Ágora · Conectar cuenta');self.resize(510,330)
  v=QVBoxLayout(self);self.kind=QComboBox();self.kind.addItems(PROVIDERS);self.kind.setCurrentText(provider if provider in PROVIDERS else 'Google');v.addWidget(self.kind)
  self.info=QLabel();self.info.setWordWrap(True);v.addWidget(self.info)
  self.field=QLineEdit();self.field.setEchoMode(QLineEdit.EchoMode.Password);self.field.setPlaceholderText('Token o clave · solo en el llavero local');v.addWidget(self.field)
  self.extra=QLineEdit();self.extra.setPlaceholderText('WhatsApp · Phone Number ID');v.addWidget(self.extra)
  from PyQt6.QtGui import QDesktopServices
  from PyQt6.QtCore import QUrl
  b=QPushButton('Abrir autorización del proveedor');b.clicked.connect(lambda:__import__('enlace').send('OpenWeb',PROVIDERS[self.kind.currentText()][1]));v.addWidget(b)
  b=QPushButton('Guardar en el llavero y comprobar');b.clicked.connect(self.save);v.addWidget(b)
  self.note=QLabel('Las cuentas privadas requieren tu autorización. No pegues claves en el chat.');self.note.setWordWrap(True);v.addWidget(self.note)
  self.kind.currentTextChanged.connect(self.update);self.update()
 def update(self):
  self.info.setText(PROVIDERS[self.kind.currentText()][0]);self.extra.setVisible(self.kind.currentText()=='WhatsApp');self.field.clear()
 def save(self):
  val=self.field.text().strip()
  if not val:return
  if self.kind.currentText()=='WhatsApp':
   if not self.extra.text().isdigit():self.note.setText('Indica el Phone Number ID.');return
   val=json.dumps({'token':val,'phone_id':self.extra.text()})
  try:secret(self.kind.currentText(),val);self.field.clear();self.accept()
  except Exception:self.note.setText('No se pudo guardar en el llavero.')
