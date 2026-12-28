import sys,os
from pathlib import Path
H=Path.home();B=H/'.local/share/nimbo-centro';sys.path[:0]=[str(B),str(H/'.local/share/taller')]
from PyQt6.QtWidgets import QApplication
from PyQt6.QtTest import QTest
from PyQt6.QtGui import QImage,QColor
import vitral,archivos as M
D=H/'Muestra'
for d in('Casa','Trabajo','Viajes','Recetas'):(D/d).mkdir(parents=True,exist_ok=True)
for n in('Presupuesto.odt','Lista de la compra.md','Contrato.pdf','Apuntes.txt','Gastos.csv'):(D/n).write_text('hola')
for i,c in enumerate(('#ff8f6b','#25c0c8','#f5b21d')):
    im=QImage(600,400,QImage.Format.Format_RGB32);im.fill(QColor(c));im.save(str(D/f'Foto {i+1}.png'))
app=QApplication(['a']);app.setQuitOnLastWindowClosed(False);vitral.choose('noche');vitral.install(app)
sh=app.shell=M.Programa(app);w=sh.open(str(D)) or sh.windows[-1];w.resize(1080,700);QTest.qWait(3500);w.grab().save('/tmp/fotos/archivos.png');print('hecho');os._exit(0)
