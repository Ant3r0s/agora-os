import os,sys,subprocess,time
from pathlib import Path
sys.path.insert(0,'/tmp/caja');os.environ['GDK_BACKEND']='wayland'
from foto import shot
B=Path.home()/'.local/share/nimbo-centro'
P=os.environ.get('P')
if P=='isla':subprocess.Popen(['python3',str(B/'isla.py')],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);time.sleep(4);subprocess.run(['notify-send','Hola','Prueba']);time.sleep(1)
elif P=='ventana':subprocess.Popen(['python3','-c','from PyQt6.QtWidgets import *;a=QApplication(["x"]);l=QLabel("hola");l.resize(400,300);l.show();a.exec()']);time.sleep(3)
else:time.sleep(3)
try:shot('x');print('BIEN',P)
except Exception as e:print('MAL',P,str(e)[-90:])
os._exit(0)
