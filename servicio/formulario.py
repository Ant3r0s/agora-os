import re,sys,subprocess,json
from urllib.parse import urlsplit
from pathlib import Path
def parse(text):
    m=re.fullmatch(r'(?:rellena|completa) (?:el |un )?formulario (?:de |en )?(https://\S+) con (.+)',text.strip(),re.I|re.S)
    if not m:return
    url=urlsplit(m[1])
    if not url.hostname or url.username or url.password or url.fragment:raise ValueError('Usa un enlace HTTPS sin credenciales.')
    fields=[]
    for part in m[2].split(';'):
        name,sep,value=map(str.strip,part.partition('='))
        if not sep or not name or not value or len(name)>80 or len(value)>500 or not name.isprintable() or not value.isprintable():raise ValueError('Usa Etiqueta=valor y separa con punto y coma.')
        fields.append([name,value])
    if len(fields)>10:raise ValueError('Hasta diez campos por solicitud.')
    return {'url':m[1],'fields':fields}
def preview(data):
    proc=subprocess.Popen([sys.executable,__file__],stdin=subprocess.PIPE,start_new_session=True)
    proc.stdin.write(json.dumps(data).encode());proc.stdin.close()
if __name__=='__main__':
    from PyQt6.QtWidgets import QApplication,QMessageBox
    from PyQt6.QtCore import Qt
    app=QApplication([])
    data=json.load(sys.stdin)
    box=QMessageBox()
    box.setWindowTitle('Nimbo · Formulario');box.setTextFormat(Qt.TextFormat.PlainText)
    box.setText('¿Abrir en Chrome y rellenar estos campos? La página podría guardar datos mientras escribes. No incluyas secretos ni datos bancarios.\n\n'+data['url']+'\n\n'+'\n'.join(k+' = '+v for k,v in data['fields']))
    box.setStandardButtons(QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.Cancel)
    box.setDefaultButton(QMessageBox.StandardButton.Cancel)
    if box.exec()==QMessageBox.StandardButton.Yes:
        proc=subprocess.Popen(['/usr/bin/node',str(Path.home()/'.local/share/nimbo/formulario.cjs')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        proc.stdin.write(json.dumps(data));proc.stdin.close()
        result=proc.stdout.readline().strip()
        QMessageBox.information(None,'Nimbo · Formulario',result or 'Sin resultado confirmado.')
