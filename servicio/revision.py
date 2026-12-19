import os,sys,io,threading,subprocess
from pathlib import Path
from PyQt6.QtCore import Qt,pyqtSignal
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QApplication,QWidget,QLabel,QLineEdit,QPlainTextEdit,QPushButton,QHBoxLayout,QVBoxLayout,QMessageBox,QFileDialog
from social import cover
from publicacion import publish
class Review(QWidget):
    result=pyqtSignal(bool,str)
    def __init__(self,path):
        super().__init__()
        self.d=path
        self.net=(path/'red.txt').read_text()
        self.jpg=(path/'portada.jpg').read_bytes()
        self.busy=False
        self.setWindowTitle('Nimbo · '+self.net+' · Revisión')
        self.setStyleSheet('QWidget{background:#f2f7ff;color:#152f50;font:14px "Noto Sans"} QLineEdit,QPlainTextEdit,QPushButton{background:white;border:1px solid #bacde8;border-radius:9px;padding:8px} QPushButton:hover{background:#dbeaff} QPushButton#publish{background:#364fab;color:white;font-weight:bold} QPushButton:disabled{color:#8190aa}')
        v=QVBoxLayout(self);v.setContentsMargins(22,18,22,18);v.setSpacing(11)
        def row(layout):
            box=QHBoxLayout();layout.addLayout(box);return box
        def button(layout,text,fn):
            q=QPushButton(text);q.clicked.connect(fn);layout.addWidget(q);return q
        top=row(v)
        header=QLabel(self.net+'   /   Borrador');header.setStyleSheet('font-size:23px;font-weight:bold')
        top.addWidget(header,1)
        button(top,'Abrir carpeta',lambda:subprocess.Popen(['xdg-open',str(path)]))
        body=row(v);left=QVBoxLayout();body.addLayout(left)
        self.image=QLabel();self.image.setFixedSize(312,312);left.addWidget(self.image)
        self.title=QLineEdit((path/'titulo.txt').read_text());self.title.setMaxLength(80);left.addWidget(self.title)
        bar=row(left);button(bar,'Redibujar',self.draw);button(bar,'Usar otra imagen',self.replace)
        self.text=QPlainTextEdit();self.text.setPlainText((path/'copy.txt').read_text());self.text.setMinimumWidth(355)
        body.addWidget(self.text,1)
        self.msg=QLabel('Revisa el texto y la imagen. Solo están en tu PC.');self.msg.setWordWrap(True);self.msg.setTextFormat(Qt.TextFormat.PlainText);v.addWidget(self.msg)
        bar=row(v);button(bar,'Copiar texto',lambda:QApplication.clipboard().setText(self.text.toPlainText()))
        button(bar,'Guardar cambios',self.save)
        self.config=QWidget();box=QVBoxLayout(self.config)
        button(bar,'Publicar con API…',lambda:self.config.setVisible(not self.config.isVisible()))
        v.addWidget(self.config);self.config.hide()
        ig=self.net=='Instagram'
        info=QLabel('Instagram profesional · ID de la cuenta y token de Instagram Login. La imagen quedará alojada públicamente en tu Cloudinary.' if ig else 'LinkedIn · identificador personal y token OAuth con permiso w_member_social. Visibilidad pública.')
        info.setWordWrap(True);box.addWidget(info)
        def field(parent,label):
            f=QLineEdit();f.setPlaceholderText(label);parent.addWidget(f);return f
        fields=row(box);self.owner=field(fields,'ID de la cuenta');self.token=field(fields,'Token temporal · no se guarda')
        self.token.setEchoMode(QLineEdit.EchoMode.Password)
        if ig:
            fields=row(box);self.cloud=field(fields,'Cloudinary · nombre de nube');self.preset=field(fields,'Preset de carga sin firma')
        self.submit=button(box,'Aprobar y publicar…',self.send);self.submit.setObjectName('publish')
        self.submit.setEnabled(not (path/'intento').exists())
        if not self.submit.isEnabled():self.msg.setText('Ya se intentó publicar. Comprueba la red antes de volver a enviar.')
        self.result.connect(self.end)
        self.render()
    def render(self):
        pix=QPixmap()
        if not pix.loadFromData(self.jpg):raise ValueError('JPEG')
        self.image.setPixmap(pix.scaled(312,312,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
    def draw(self):
        try:
            if not self.title.text().strip():raise ValueError()
            self.jpg=cover(self.title.text(),self.net);self.render()
        except Exception:self.msg.setText('Escribe un título más corto.')
    def replace(self):
        from PIL import Image,ImageOps
        f,_=QFileDialog.getOpenFileName(self,'Elige imagen','','Imagen (*.jpg *.jpeg *.png *.webp)')
        if not f:return
        try:
            with Image.open(f) as im:
                if im.width*im.height>24000000:raise ValueError()
                buf=io.BytesIO()
                ImageOps.fit(ImageOps.exif_transpose(im).convert('RGB'),(1080,1080)).save(buf,'JPEG',quality=93)
                self.jpg=buf.getvalue();self.render()
        except Exception:self.msg.setText('No se pudo leer esa imagen.')
    def save(self):
        try:
            for name,data in [('copy.txt',self.text.toPlainText().encode()),('titulo.txt',self.title.text().encode()),('portada.jpg',self.jpg)]:
                import tempfile
                with tempfile.NamedTemporaryFile(dir=self.d,delete=False) as t:t.write(data)
                Path(t.name).replace(self.d/name)
            self.msg.setText('Guardado en '+str(self.d))
            return True
        except OSError:self.msg.setText('No pude guardar los cambios.');return False
    def send(self):
        owner=self.owner.text().strip();token=self.token.text().strip()
        caption=self.text.toPlainText().strip();jpg=self.jpg
        cloud,preset=(self.cloud.text().strip(),self.preset.text().strip()) if self.net=='Instagram' else ('','')
        import re
        if not re.fullmatch('[A-Za-z0-9_-]{1,100}',owner) or not token or not 1<=len(caption)<=2200 or (self.net=='Instagram' and not (owner.isdecimal() and re.fullmatch('[A-Za-z0-9_-]+',cloud) and re.fullmatch('[A-Za-z0-9_-]+',preset))):
            self.msg.setText('Comprueba ID, token, configuración y texto de hasta 2200 caracteres.');return
        warning=f'¿Publicar ahora este texto y la imagen visible en {self.net}, cuenta {owner}, de forma pública?'
        if cloud:warning+=' La imagen se subirá a Cloudinary, nube '+cloud+', y podrá permanecer allí aunque falle la publicación.'
        choice=QMessageBox.question(self,'Confirmar envío',warning,QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)
        if choice!=QMessageBox.StandardButton.Yes or not self.save():return
        try:(self.d/'intento').touch(exist_ok=False)
        except OSError:self.msg.setText('Ya hay un intento o la carpeta no admite escritura.');return
        self.busy=True;self.setEnabled(False);self.token.clear();self.msg.setText('Enviando la versión aprobada…')
        def work():
            try:self.result.emit(True,publish(self.net,owner,token,caption,jpg,cloud,preset))
            except Exception:self.result.emit(False,'Sin confirmar. Revisa la cuenta antes de repetir. No se reintentará automáticamente.')
        threading.Thread(target=work,daemon=True).start()
    def end(self,ok,msg):
        self.busy=False;self.setEnabled(True);self.submit.setEnabled(False)
        self.msg.setText(('Publicación confirmada · '+msg) if ok else msg)
        if ok:(self.d/'publicado.txt').write_text(msg)
    def closeEvent(self,event):
        if self.busy:event.ignore()
        else:event.accept()
if __name__=='__main__':
    app=QApplication([])
    w=Review(Path(sys.argv[1]));w.show();sys.exit(app.exec())
