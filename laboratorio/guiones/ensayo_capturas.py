from PyQt6.QtGui import QImage,QColor
def antes(M):
    M.Ventana.shoot=lambda self,*a:print('captura',a)
def ensayo(w):
    i=QImage(600,300,QImage.Format.Format_RGB32);i.fill(QColor('#fff'));w.fresh(i)
