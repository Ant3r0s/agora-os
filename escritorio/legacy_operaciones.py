"""Operaciones Kali dentro del Legacy existente, con su mismo tema y controles."""
import codecs,json,re,shlex,sys,time,uuid
from pathlib import Path
from PyQt6.QtCore import QObject,QProcess,QTimer,pyqtSignal,Qt,QUrl
from PyQt6.QtGui import QDesktopServices,QTextCursor
from PyQt6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QComboBox,QLineEdit,QPlainTextEdit,QSplitter,QListWidget,QListWidgetItem,QFrame,QInputDialog,QSpinBox
from seguridad_vista import head,mono,SandboxCanvas
from conversacion import button
from tablero import Board
from extras import text
import nimbo_seguridad as seg
sys.path.insert(0,str(Path.home()/'.local/share/agora-legacy'))
import legacy_cli as core
CLI=Path.home()/'.local/bin/agora-legacy'
class Jobs(QObject):
 changed=pyqtSignal()
 def __init__(self,parent):
  super().__init__(parent);self.process=QProcess(self);self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels);self.process.readyReadStandardOutput.connect(self.read);self.process.finished.connect(self.finished);self.process.errorOccurred.connect(self.error);self.output='';self.id='';self.active=False;self.decoder=codecs.getincrementaldecoder('utf-8')('replace');self.flush=QTimer(self);self.flush.setSingleShot(True);self.flush.setInterval(120);self.flush.timeout.connect(self.changed.emit)
 def read(self):
  self.output=(self.output+self.decoder.decode(bytes(self.process.readAllStandardOutput())))[-150000:]
  if not self.flush.isActive():self.flush.start()
 def launch(self,args):
  if self.active:raise RuntimeError('Hay una operación activa; puedes verla o detenerla.')
  self.active=True;self.id=uuid.uuid4().hex[:16];self.output='';self.decoder.reset();self.process.start(str(CLI),[*args[:1],'--id',self.id,*args[1:]]);self.changed.emit()
 def finished(self,*_):self.read();self.active=False;self.output+=f'\n[Proceso terminado · salida {self.process.exitCode()}]\n';self.changed.emit()
 def error(self,error):
  if error==QProcess.ProcessError.FailedToStart:self.active=False;self.output+='\nNo se pudo iniciar: '+self.process.errorString();self.changed.emit()
 def cancel(self):
  if self.active:self.process.terminate()
class Operations(QWidget):
 def __init__(self,legacy):
  super().__init__();self.legacy=legacy;self.hub=legacy.hub
  if not hasattr(self.hub,'legacy_operations'):self.hub.legacy_operations=Jobs(self.hub.app)
  self.manager=self.hub.legacy_operations;self.manager.changed.connect(self.render);v=QVBoxLayout(self);v.setContentsMargins(0,0,0,0);v.setSpacing(7)
  top=QHBoxLayout();v.addLayout(top);top.addWidget(head('KALI · OPERACIONES',18,'#ff5a5a'));top.addStretch();self.state=text('Kali bajo demanda','muted');top.addWidget(self.state)
  row=QHBoxLayout();v.addLayout(row)
  for title,fn in [('Terminal Kali',self.terminal),('Terminal root',lambda:self.terminal(True)),('Instalar paquete',self.install),('Carpeta de trabajo',lambda:self.folder(core.WORK)),('Informes',lambda:self.folder(core.REPORTS))]:row.addWidget(button(title,fn))
  self.profile=QComboBox();self.profile.addItems(['Prueba real de laboratorio','Inventario de herramientas','Puertos TCP','Cabeceras HTTP','Consulta DNS','Orden personalizada'])
  row=QHBoxLayout();v.addLayout(row);row.addWidget(self.profile);self.target=QLineEdit('127.0.0.1');self.target.setPlaceholderText('Objetivo · IP, dominio o URL');row.addWidget(self.target,1);self.ports=QLineEdit('22,80,443,8080,8443');self.ports.setMaximumWidth(185);self.ports.setToolTip('Puertos TCP: listas, rangos o todos');row.addWidget(self.ports);self.ports.hide();self.go=button('▶ Ejecutar',self.run,primary=True);row.addWidget(self.go);self.stop=button('■ Detener operación',self.cancel);row.addWidget(self.stop)
  self.seconds=QSpinBox();self.seconds.setRange(10,86400);self.seconds.setValue(300);self.seconds.setSuffix(' s');self.seconds.setToolTip('Tiempo máximo de la operación');row.insertWidget(row.count()-2,self.seconds)
  self.command=QLineEdit();self.command.setPlaceholderText('Orden dentro de Kali, por ejemplo: nmap --unprivileged -sT -Pn -p 80,443 127.0.0.1');mono(self.command);v.addWidget(self.command);self.command.hide();self.profile.currentIndexChanged.connect(self.profile_changed)
  split=Board(group="Kali");v.addWidget(split,1);frame=QFrame();frame.setObjectName('card');column=QVBoxLayout(frame);self.canvas=SandboxCanvas();self.canvas.set_style('radar');self.canvas.setMinimumHeight(140);self.canvas.timer.stop();column.addWidget(self.canvas,1);self.summary=text('Sin una operación activa. Los resultados se dibujan desde la salida real.','muted');self.summary.setWordWrap(True);column.addWidget(self.summary);frame.setProperty('habitatSizeKey','Monitor de operación');split.add("monitor",frame,(0,0,4,24))
  self.out=QPlainTextEdit();self.out.setReadOnly(True);self.out.setMaximumBlockCount(2500);mono(self.out);self.out.setProperty("habitatSizeKey","Salida de Kali");split.add("salida",self.out,(4,0,8,24))
  row=QHBoxLayout();v.addLayout(row);row.addWidget(text('ÚLTIMOS INFORMES','eyebrow'));row.addStretch();row.addWidget(button('Abrir informe',self.open_report));row.addWidget(button('Actualizar',self.refresh))
  self.reports=QListWidget();self.reports.setMaximumHeight(105);self.reports.itemDoubleClicked.connect(lambda _:self.open_report());v.addWidget(self.reports)
  note=text('Terminal y herramientas reales dentro de Kali · archivos en Documents/Legacy · informes en Documents/Informes/Legacy · 768 MiB máximo · se apaga al terminar si estaba parado.','muted');note.setWordWrap(True);v.addWidget(note);self.timer=QTimer(self);self.timer.setInterval(1200);self.timer.timeout.connect(self.refresh);self.last_ports=set();self.render()
 def profile_changed(self,index):self.command.setVisible(index==5);self.ports.setVisible(index==2)
 def folder(self,path):
  path.mkdir(parents=True,exist_ok=True);self.legacy.screen.command_app(['dolphin','--new-window',str(path)],'org.kde.dolphin')
 def terminal(self,root=False):self.legacy.konsole(['konsole','--noclose','-e',str(CLI),'shell',*(['--root'] if root else [])])
 def cancel(self):
  if self.manager.active:self.manager.cancel()
  else:self.hub.submit('legacy-kali-stop',core.cancel,lambda _:None)
 def install(self):
  names,ok=QInputDialog.getText(self,'Paquetes de Kali','Nombres de paquetes apt separados por espacios:')
  if ok and names.strip():
   packages=names.split()
   if not all(re.fullmatch('[a-z0-9][a-z0-9+.-]{0,80}',p) for p in packages):self.legacy.toast('Usa nombres de paquetes apt.');return
   self.launch(['install','--timeout','1800','--',*packages])
 def launch(self,args):
  try:self.manager.launch([args[0],'--timeout',str(self.seconds.value()),*args[1:]]);self.last_ports=set();self.canvas.reset();self.canvas.timer.start()
  except RuntimeError as error:self.legacy.toast(str(error))
 def run(self):
  index=self.profile.currentIndex();target=self.target.text().strip()
  if index==0:self.launch(['selftest']);return
  if index==1:self.launch(['run','--title','Herramientas instaladas','--','dpkg-query','-W','-f=${Package}\t${Version}\n']);return
  if index==5:
   try:argv=shlex.split(self.command.text())
   except ValueError as error:self.legacy.toast(str(error));return
   if not argv:self.legacy.toast('Escribe una orden.');return
   if target and not self.legacy._scope_ok(target,seg.action_for(Path(argv[0]).name)):return
  elif index==2:
   host=seg.host_of(target)
   if not host:self.legacy.toast('Indica una IP o un dominio válido.');return
   if not self.legacy._scope_ok(target,'scan'):return
   ports=self.ports.text().strip().lower()
   if ports=='todos':ports='1-65535'
   if not re.fullmatch(r'[0-9,-]+',ports):self.legacy.toast('Usa puertos, rangos o todos.');return
   try:
    for item in ports.split(','):
     values=[int(v) for v in item.split('-')];assert 1<=len(values)<=2 and all(1<=n<=65535 for n in values) and values[0]<=values[-1]
   except (ValueError,AssertionError):self.legacy.toast('Puertos válidos: 1 a 65535; rangos de menor a mayor.');return
   argv=['nmap','--unprivileged','-sT','-Pn','--reason','--host-timeout',str(max(5,self.seconds.value()-5))+'s','--max-retries','1','-p',ports,host]
  elif index==3:
   from urllib.parse import urlsplit
   if '://' not in target:target='https://'+target
   p=urlsplit(target)
   if p.scheme not in ('http','https') or not p.hostname or p.username:self.legacy.toast('Usa una URL http/https sin credenciales.');return
   argv=['curl','-I','--connect-timeout','8','--max-time','30','--',target]
  else:
   host=seg.host_of(target)
   if not host:self.legacy.toast('Indica un dominio válido.');return
   argv=['dig','+noall','+answer',host]
  self.launch(['run','--title',self.profile.currentText(),'--target',target,'--',*argv])
 def render(self):
  m=self.manager;records=core.jobs();external=(next((r for r in records if r['status']=='ejecutando'),None) or (records[0] if records else None)) if not m.active else None;active=m.active or bool(external and external['status']=='ejecutando');output=m.output
  if external:
   file=Path(external['folder'])/'salida.log'
   try:
    with file.open('rb') as f:f.seek(max(0,file.stat().st_size-150000));output=f.read().decode(errors='replace')
   except OSError:output='Preparando la operación…'
  bar=self.out.verticalScrollBar();follow=bar.value()>=bar.maximum()-6;value=bar.value();self.out.setPlainText(output) if self.out.toPlainText()!=output else None
  bar.setValue(bar.maximum() if follow else value);self.go.setEnabled(not active);self.stop.setEnabled(active)
  ports=set(re.findall(r'^(\d+)/(?:tcp|udp)\s+open\b',output,re.M))
  for p in ports-self.last_ports:self.canvas.pulse({'kind':'hit','label':p})
  self.last_ports=ports;self.summary.setText(('OPERACIÓN EN CURSO' if active else 'Última operación finalizada' if m.id else 'Preparado')+f' · {len(ports)} puertos abiertos observados\n'+('Salida e informe verificables, sin porcentaje de progreso inventado.'))
  if not active:self.canvas.timer.stop();self.refresh_reports()
  elif self.isVisible():self.canvas.timer.start()
 def refresh_reports(self):
  current=self.reports.currentItem();key=current.data(Qt.ItemDataRole.UserRole).get('id') if current else None;self.reports.clear()
  for row in core.jobs()[:20]:
   item=QListWidgetItem(row['status'].upper()+' · '+row['title']+' · '+row['id']);item.setData(Qt.ItemDataRole.UserRole,row);self.reports.addItem(item)
   if row['id']==key:self.reports.setCurrentItem(item)
  if not self.reports.currentItem() and self.reports.count():self.reports.setCurrentRow(0)
 def refresh(self):
  from PyQt6 import sip
  def ready(info):
   if not sip.isdeleted(self):self.state.setText('● KALI ACTIVO' if info['running'] else '○ KALI PARADO · bajo demanda')
  if not hasattr(self,'last_status') or time.monotonic()-self.last_status>5:
   self.last_status=time.monotonic();self.hub.submit('legacy-kali-status',core.status,ready)
  self.refresh_reports();self.render_external()
 def render_external(self):
  if not self.manager.active:self.render()
 def open_report(self):
  item=self.reports.currentItem()
  if item:
   row=item.data(Qt.ItemDataRole.UserRole);path=row.get('report_html')
   if path and Path(path).is_file():QDesktopServices.openUrl(QUrl.fromLocalFile(path))
 def showEvent(self,event):self.timer.start();self.refresh();self.render();super().showEvent(event)
 def hideEvent(self,event):self.timer.stop();self.canvas.timer.stop();super().hideEvent(event)
