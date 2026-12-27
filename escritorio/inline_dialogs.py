"""Preguntas y formularios como tarjetas dentro de su pantalla de Ágora."""
from pathlib import Path
from PyQt6.QtCore import Qt,QEvent,QEventLoop,QObject
from PyQt6.QtWidgets import QApplication,QDialog,QFrame,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QMessageBox,QInputDialog,QLineEdit,QFileDialog,QSizePolicy
from PyQt6 import sip
_hub=None;_layers=[];_installed=False;_exec=QDialog.exec;_open=QDialog.open
def host(parent=None):
 node=parent
 while node is not None:
  if node in getattr(_hub,'windows',[]):return node
  node=node.parentWidget() if hasattr(node,'parentWidget') else None
 active=QApplication.activeWindow()
 if active in getattr(_hub,'windows',[]):return active
 return next((w for w in getattr(_hub,'windows',[]) if w.output_name==getattr(_hub,'interaction_screen',None)),None) or next(iter(getattr(_hub,'windows',[])),None)
class Layer(QFrame):
 def __init__(self,screen,dialog):
  super().__init__(screen);self.setObjectName('inlineQuestionLayer');self.setStyleSheet('QFrame#inlineQuestionLayer{background:rgba(0,0,0,110);}')
  self.origin=screen.output_name;self.dialog=dialog;self.old_parent=dialog.parentWidget();self.old_flags=dialog.windowFlags();self.old_modality=dialog.windowModality();self.done=False
  layout=QVBoxLayout(self);layout.setContentsMargins(24,16,24,16);layout.addStretch();row=QHBoxLayout();row.addStretch();self.card=QFrame();self.card.setObjectName('opaco');self.card.setMaximumWidth(min(900,screen.width()-48));box=QVBoxLayout(self.card);box.setContentsMargins(18,14,18,16)
  heading=QHBoxLayout();title=QLabel(dialog.windowTitle() or 'Ágora');title.setObjectName('title');title.setWordWrap(True);heading.addWidget(title,1);close=QPushButton('×');close.setToolTip('Cancelar');close.clicked.connect(dialog.reject);heading.addWidget(close);box.addLayout(heading)
  dialog.setWindowModality(Qt.WindowModality.NonModal);dialog.setParent(self.card,Qt.WindowType.Widget);dialog.setWindowFlags(Qt.WindowType.Widget);dialog.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Preferred);box.addWidget(dialog);row.addWidget(self.card,1);row.addStretch();layout.addLayout(row);layout.addStretch();self.resize_to_screen(screen);screen.installEventFilter(self);self.setFocusPolicy(Qt.FocusPolicy.StrongFocus);_layers.append(self)
 def resize_to_screen(self,screen):self.setGeometry(screen.rect());self.card.setMaximumWidth(min(900,max(280,screen.width()-48)))
 def eventFilter(self,obj,event):
  if event.type()==QEvent.Type.Resize and obj is self.parentWidget():self.resize_to_screen(obj)
  return False
 def keyPressEvent(self,event):
  if event.key()==Qt.Key.Key_Escape:self.dialog.reject()
  else:super().keyPressEvent(event)
 def present(self):
  screen=self.parentWidget();hub=getattr(screen,'hub',None);native=getattr(hub,'native',None)
  if native and native.views.get(screen.output_name) is screen.stack.currentWidget():hub.foreground=True;native.hide(screen)
  self.show();self.raise_();self.dialog.show();self.dialog.setFocus()
 def release(self):
  if self.done:return
  self.done=True
  if self in _layers:_layers.remove(self)
  self.hide()
  if not sip.isdeleted(self.dialog):
   self.dialog.hide();parent=self.old_parent if self.old_parent and not sip.isdeleted(self.old_parent) else None;self.dialog.setParent(parent,self.old_flags);self.dialog.setWindowModality(self.old_modality)
  screen=self.parentWidget();native=getattr(getattr(screen,'hub',None),'native',None)
  if native and not any(l.parentWidget() is screen for l in _layers):
   view=native.views.get(screen.output_name)
   if view and screen.stack.currentWidget() is view:native.fit(view)
  self.deleteLater()
def execute(dialog):
 screen=host(dialog.parentWidget())
 if not screen:return _exec(dialog)
 loop=QEventLoop();result=[int(QDialog.DialogCode.Rejected)];layer=Layer(screen,dialog)
 def finish(code):result[0]=code;loop.quit()
 dialog.finished.connect(finish);dialog.destroyed.connect(loop.quit);layer.present();loop.exec()
 if not sip.isdeleted(dialog):
  try:dialog.finished.disconnect(finish);dialog.destroyed.disconnect(loop.quit)
  except (TypeError,RuntimeError):pass
 layer.release();return result[0]
def open_inline(dialog):
 screen=host(dialog.parentWidget())
 if not screen:return _open(dialog)
 layer=Layer(screen,dialog);dialog.finished.connect(lambda _:layer.release());layer.present()
def sign(icon):
 '''El dibujo de la pregunta, en piezas de vidrio como los demás.'''
 import vitral_ciudad
 return vitral_ciudad.pixmap('fortaleza' if icon in (QMessageBox.Icon.Warning,QMessageBox.Icon.Critical) else 'agora',44)
def message(icon,parent,title,body,buttons=QMessageBox.StandardButton.Ok,default=QMessageBox.StandardButton.NoButton):
 dialog=QMessageBox(parent);dialog.setIcon(icon);dialog.setIconPixmap(sign(icon));dialog.setWindowTitle(title);dialog.setText(body);dialog.setStandardButtons(buttons)
 if default!=QMessageBox.StandardButton.NoButton:dialog.setDefaultButton(default)
 execute(dialog);button=dialog.clickedButton()
 result=dialog.standardButton(button) if button else QMessageBox.StandardButton.Cancel;dialog.deleteLater();return result
def get_text(parent,title,label,echo=QLineEdit.EchoMode.Normal,text='',flags=Qt.WindowType.Widget,inputMethodHints=Qt.InputMethodHint.ImhNone):
 d=QInputDialog(parent);d.setWindowTitle(title);d.setLabelText(label);d.setTextValue(text);d.setTextEchoMode(echo);d.setInputMethodHints(inputMethodHints);ok=execute(d)==int(QDialog.DialogCode.Accepted);value=d.textValue() if ok else text;d.deleteLater();return value,ok
def get_item(parent,title,label,items,current=0,editable=True,flags=Qt.WindowType.Widget,inputMethodHints=Qt.InputMethodHint.ImhNone):
 d=QInputDialog(parent);d.setWindowTitle(title);d.setLabelText(label);d.setComboBoxItems(items);d.setComboBoxEditable(editable)
 if items:d.setTextValue(items[max(0,min(current,len(items)-1))])
 ok=execute(d)==int(QDialog.DialogCode.Accepted);value=d.textValue() if ok else '';d.deleteLater();return value,ok
def get_int(parent,title,label,value=0,min=-2147483647,max=2147483647,step=1,flags=Qt.WindowType.Widget):
 d=QInputDialog(parent);d.setWindowTitle(title);d.setLabelText(label);d.setInputMode(QInputDialog.InputMode.IntInput);d.setIntRange(min,max);d.setIntStep(step);d.setIntValue(value);ok=execute(d)==1;result=d.intValue() if ok else value;d.deleteLater();return result,ok
def get_double(parent,title,label,value=0.,min=-2147483647.,max=2147483647.,decimals=1,flags=Qt.WindowType.Widget,step=1.):
 d=QInputDialog(parent);d.setWindowTitle(title);d.setLabelText(label);d.setInputMode(QInputDialog.InputMode.DoubleInput);d.setDoubleRange(min,max);d.setDoubleDecimals(decimals);d.setDoubleStep(step);d.setDoubleValue(value);ok=execute(d)==1;result=d.doubleValue() if ok else value;d.deleteLater();return result,ok
def get_multiline(parent,title,label,text='',flags=Qt.WindowType.Widget,inputMethodHints=Qt.InputMethodHint.ImhNone):
 d=QInputDialog(parent);d.setWindowTitle(title);d.setLabelText(label);d.setOption(QInputDialog.InputDialogOption.UsePlainTextEditForTextInput,True);d.setTextValue(text);ok=execute(d)==1;value=d.textValue() if ok else text;d.deleteLater();return value,ok
def choose_file(parent=None,caption='',directory='',filter='',initialFilter='',options=QFileDialog.Option(0),mode='open'):
 d=QFileDialog(parent,caption,directory,filter);d.setOptions(options|QFileDialog.Option.DontUseNativeDialog);d.setMinimumSize(420,300)
 if initialFilter:d.selectNameFilter(initialFilter)
 d.setFileMode(QFileDialog.FileMode.Directory if mode=='directory' else QFileDialog.FileMode.ExistingFiles if mode=='many' else QFileDialog.FileMode.AnyFile if mode=='save' else QFileDialog.FileMode.ExistingFile)
 if mode=='directory':d.setOption(QFileDialog.Option.ShowDirsOnly,True)
 if mode=='save':d.setAcceptMode(QFileDialog.AcceptMode.AcceptSave);d.setOption(QFileDialog.Option.DontConfirmOverwrite,True)
 while execute(d)==1:
  selected=d.selectedFiles();name=selected[0] if selected else ''
  if mode=='save' and name and Path(name).exists() and not options&QFileDialog.Option.DontConfirmOverwrite:
   result=message(QMessageBox.Icon.Question,parent,'Sustituir archivo','El archivo ya existe. ¿Quieres sustituirlo?\n'+name,QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Cancel)
   if result!=QMessageBox.StandardButton.Yes:continue
  result=((selected if mode=='many' else name),d.selectedNameFilter());d.deleteLater();return result
 result=(([] if mode=='many' else ''),d.selectedNameFilter());d.deleteLater();return result
def install(app,hub):
 global _hub,_installed
 _hub=hub
 if _installed:return
 _installed=True;QDialog.exec=execute;QDialog.open=open_inline
 for name,icon in [('question',QMessageBox.Icon.Question),('warning',QMessageBox.Icon.Warning),('critical',QMessageBox.Icon.Critical),('information',QMessageBox.Icon.Information)]:
  default_buttons=QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No if name=='question' else QMessageBox.StandardButton.Ok
  def fn(parent,title,text,buttons=default_buttons,defaultButton=QMessageBox.StandardButton.NoButton,kind=icon):return message(kind,parent,title,text,buttons,defaultButton)
  setattr(QMessageBox,name,staticmethod(fn))
 QInputDialog.getText=staticmethod(get_text);QInputDialog.getItem=staticmethod(get_item);QInputDialog.getInt=staticmethod(get_int);QInputDialog.getDouble=staticmethod(get_double);QInputDialog.getMultiLineText=staticmethod(get_multiline)
 QFileDialog.getOpenFileName=staticmethod(lambda parent=None,caption='',directory='',filter='',initialFilter='',options=QFileDialog.Option(0):choose_file(parent,caption,directory,filter,initialFilter,options,'open'))
 QFileDialog.getOpenFileNames=staticmethod(lambda parent=None,caption='',directory='',filter='',initialFilter='',options=QFileDialog.Option(0):choose_file(parent,caption,directory,filter,initialFilter,options,'many'))
 QFileDialog.getSaveFileName=staticmethod(lambda parent=None,caption='',directory='',filter='',initialFilter='',options=QFileDialog.Option(0):choose_file(parent,caption,directory,filter,initialFilter,options,'save'))
 QFileDialog.getExistingDirectory=staticmethod(lambda parent=None,caption='',directory='',options=QFileDialog.Option.ShowDirsOnly:choose_file(parent,caption,directory,'','',options,'directory')[0])
def detach(hub):
 for layer in list(_layers):
  if not layer.done:layer.hide();layer.setParent(None)
def restore(hub):
 for layer in list(_layers):
  if layer.done:continue
  screen=next((w for w in hub.windows if w.output_name==layer.origin),None) or next(iter(hub.windows),None)
  if screen:layer.setParent(screen,Qt.WindowType.Widget);screen.installEventFilter(layer);layer.resize_to_screen(screen);layer.present()
