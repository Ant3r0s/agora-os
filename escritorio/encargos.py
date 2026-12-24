"""Encargos avanzados y vinculación local de Telegram, dentro de Ágora."""
import json,time,subprocess
from pathlib import Path
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtCore import QUrl
from PyQt6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QLabel,QLineEdit,QPlainTextEdit,QComboBox,QPushButton,QListWidget,QListWidgetItem,QTabWidget,QApplication
from nimbo_largo import list_jobs,PROJECTS,cancel
import nimbo_telegram as telegram
class Advanced(QWidget):
 def __init__(self,screen):
  super().__init__();self.screen=screen;self.hub=screen.hub;v=QVBoxLayout(self);v.setContentsMargins(0,0,0,0);title=QLabel('Encargos');title.setObjectName('title');v.addWidget(title);self.tabs=QTabWidget();v.addWidget(self.tabs,1)
  body=QWidget();layout=QVBoxLayout(body);self.tabs.addTab(body,'Encargos y aplicaciones');self.screen.brain_bar(layout)
  note=QLabel('Piensa el motor que elijas, Codex o Claude, y reparte el trabajo entre los especialistas de la ciudad. Lo ves en Actividad. Un encargo pesado a la vez, con un máximo de 30 minutos.');note.setWordWrap(True);layout.addWidget(note)
  row=QHBoxLayout();layout.addLayout(row);self.mode=QComboBox();self.mode.addItem('Proyecto / encargo largo','proyecto');self.mode.addItem('Control de aplicaciones','pantalla');row.addWidget(self.mode)
  self.project=QComboBox();self.project.addItem('Crear proyecto nuevo','')
  if PROJECTS.exists():
   for path in sorted(PROJECTS.iterdir(),key=lambda p:p.stat().st_mtime,reverse=True)[:80]:
    if path.is_dir() and not path.name.startswith('.'):self.project.addItem('Continuar: '+path.name,path.name)
  row.addWidget(self.project,1)
  self.goal=QPlainTextEdit();self.goal.setPlaceholderText('Ejemplo: crea una aplicación de inventario con varios archivos, pruébala, corrige los fallos y explícame cómo abrirla.\nO: abre Chrome, busca jazz en YouTube y reproduce el primer vídeo.');self.goal.setMinimumHeight(75);self.goal.setMaximumHeight(115);layout.addWidget(self.goal)
  row=QHBoxLayout();layout.addLayout(row);send=QPushButton('Enviar y ver actividad');send.setObjectName('primary');send.clicked.connect(self.send);row.addWidget(send);button=QPushButton('Ver Actividad');button.clicked.connect(lambda:screen.page('agents'));row.addWidget(button)
  self.jobs=QListWidget();layout.addWidget(self.jobs,1);self.jobs.setMinimumHeight(110);self.signature=None
  row=QHBoxLayout();layout.addLayout(row)
  for title,fn in [('Actualizar',self.refresh),('Abrir proyecto',self.open_project),('Continuar este proyecto',self.continue_project),('■ Detener encargo',self.stop)]:
   button=QPushButton(title);button.clicked.connect(fn);row.addWidget(button)
  self.info=QLabel('Cada entrega indica archivos comprobados en disco, pruebas y memoria observada. El control visual necesita la sesión desbloqueada; algunos clics requieren aceptar el portal de KDE la primera vez.');self.info.setWordWrap(True);layout.addWidget(self.info)
  bot=QWidget();bv=QVBoxLayout(bot);self.tabs.addTab(bot,'Telegram')
  help=QLabel('1. En Telegram abre @BotFather y crea un bot con /newbot.\n2. Pega aquí el token del bot nuevo y pulsa Vincular. Se guarda en el llavero.\n3. Abre tu bot, envía el código mostrado y confirma tu cuenta aquí.\nSolo esa cuenta privada podrá dar órdenes. El PC debe estar encendido y conectado.');help.setWordWrap(True);bv.addWidget(help)
  self.token=QLineEdit();self.token.setEchoMode(QLineEdit.EchoMode.Password);self.token.setPlaceholderText('Token del bot nuevo · se guarda en el llavero, no en el chat');bv.addWidget(self.token)
  row=QHBoxLayout();bv.addLayout(row);self.pair_button=QPushButton('Vincular bot');self.pair_button.clicked.connect(self.pair);row.addWidget(self.pair_button);openbot=QPushButton('Abrir mi bot');openbot.clicked.connect(self.open_bot);row.addWidget(openbot)
  self.pair_info=QLabel('Telegram aún no vinculado.');self.pair_info.setWordWrap(True);self.pair_info.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse);bv.addWidget(self.pair_info)
  self.candidate=QLabel();self.candidate.setWordWrap(True);bv.addWidget(self.candidate)
  row=QHBoxLayout();bv.addLayout(row);self.authorize=QPushButton('Autorizar esta cuenta y activar');self.authorize.clicked.connect(self.confirm);self.authorize.setEnabled(False);row.addWidget(self.authorize);disconnect=QPushButton('Desconectar Telegram');disconnect.clicked.connect(self.disconnect);row.addWidget(disconnect)
  commands=QLabel(telegram.HELP);commands.setWordWrap(True);bv.addWidget(commands);bv.addStretch();self.bot_name='';self.refresh()
 def send(self):
  from assistant import send_agent
  goal=self.goal.toPlainText().strip()
  if not goal:self.goal.setFocus();self.screen.toast('Encargos','Escribe primero qué quieres conseguir.');return
  payload={'goal':goal,'mode':self.mode.currentData(),'project':self.project.currentData(),'screen':self.screen.output_name}
  route=self.hub.route;hub=self.hub;origin=self.screen.output_name;self.screen.page('agents')
  def done(result):
   message=result.get('message','Sin respuesta')
   for window in hub.windows:
    if hasattr(window,'activity'):window.activity.append(message)
    if window.output_name==origin:window.toast('Encargo',message)
  hub.submit('encargo-'+str(time.monotonic()),lambda:send_agent({'integration':payload,'model':route}),done)
 def chosen(self,needs_project=False):
  '''El encargo elegido, o un aviso claro de qué falta.'''
  job=self.current()
  if not job:self.screen.toast('Encargos','Elige antes un encargo de la lista.');return None
  if needs_project and not job.get('project'):self.screen.toast('Encargos','Ese encargo no dejó archivos.');return None
  return job
 def current(self):
  item=self.jobs.currentItem()
  return item.data(Qt.ItemDataRole.UserRole) if item else None
 def open_project(self):
  job=self.chosen(True)
  if job and Path(job.get('project','')).is_dir() and job.get('project'):self.screen.command_app(['dolphin','--new-window',job['project']],'org.kde.dolphin')
 def continue_project(self):
  job=self.chosen(True)
  if job and job.get('project'):
   name=Path(job['project']).name;index=self.project.findData(name)
   if index<0:self.project.addItem('Continuar: '+name,name);index=self.project.findData(name)
   self.project.setCurrentIndex(index);self.mode.setCurrentIndex(0);self.goal.setFocus()
 def stop(self):
  job=self.chosen()
  if job and job.get('status') not in ('preparando','ejecutando'):self.screen.toast('Encargos','Ese encargo ya había terminado.');return
  if job:self.hub.submit('parar-'+job['id'],lambda:cancel(job['id']),lambda _:self.refresh())
 def refresh(self,*_):
  jobs=list_jobs();signature=repr([(job['id'],job['status'],job.get('last'),job.get('peak_mib')) for job in jobs])
  if signature!=self.signature:
   current=self.current();self.jobs.clear()
   for job in jobs:
    item=QListWidgetItem(job['status'].upper()+' · '+job['id']+' · '+job.get('goal','')[:85]+'\n'+job.get('last','')[:130]);item.setData(Qt.ItemDataRole.UserRole,job);self.jobs.addItem(item)
    if current and current['id']==job['id']:self.jobs.setCurrentItem(item)
   self.signature=signature
  pair=telegram.load(telegram.PAIR);config=telegram.load(telegram.CONFIG);status=telegram.load(telegram.STATUS)
  self.bot_name=status.get('username') or config.get('bot_username') or self.bot_name
  if pair.get('code') and time.time()<pair.get('expires',0):self.pair_info.setText('En tu bot envía: /vincular '+pair['code']+'\nCaduca en '+str(max(0,int(pair['expires']-time.time())))+' segundos.')
  elif config.get('enabled'):self.pair_info.setText('Telegram activado para '+config.get('name','tu cuenta')+' · '+status.get('state','comprobando'))
  else:self.pair_info.setText('Telegram desconectado. Crea el bot y pulsa Vincular para empezar.')
  candidate=pair.get('candidate');self.authorize.setEnabled(bool(candidate) and time.time()<pair.get('expires',0));self.candidate.setText(('Cuenta detectada: '+candidate.get('name','')+' @'+candidate.get('username','')+' · ID '+str(candidate['user_id'])+'\nConfirma solo si es tu cuenta.') if candidate else '')
 def pair(self):
  token=self.token.text().strip()
  if not token:self.token.setFocus();self.screen.toast('Telegram','Pega primero el token de tu bot.');return
  self.pair_button.setEnabled(False);self.pair_info.setText('Comprobando bot y preparando vinculación…');hub=self.hub
  def work():
   try:return {'ok':True,**telegram.prepare(token)}
   except Exception as error:return {'ok':False,'error':str(error)[:200]}
  def done(result):
   from PyQt6 import sip
   if sip.isdeleted(self):return
   self.pair_button.setEnabled(True);self.token.clear()
   if result['ok']:self.bot_name=result['username'];self.refresh()
   else:self.pair_info.setText(result['error'])
  hub.submit('telegram-vincular',work,done)
 def confirm(self):
  def work():
   try:telegram.authorize();return 'Telegram activado para tu cuenta.'
   except Exception as error:return str(error)[:200]
  def done(result):
   from PyQt6 import sip
   if not sip.isdeleted(self):self.screen.toast('Telegram',result);self.refresh()
  self.hub.submit('telegram-autorizar',work,done)
 def disconnect(self):
  def done(_):
   from PyQt6 import sip
   if not sip.isdeleted(self):self.refresh()
  self.hub.submit('telegram-desconectar',telegram.disconnect,done)
 def open_bot(self):
  if not self.bot_name:self.screen.toast('Telegram','Todavía no hay ningún bot vinculado.');return
  if self.bot_name:QDesktopServices.openUrl(QUrl('https://t.me/'+self.bot_name))
 def showEvent(self,event):self.refresh();super().showEvent(event)
