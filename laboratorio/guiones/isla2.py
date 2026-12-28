import os,sys,subprocess,time,json,ast
from pathlib import Path
B=Path.home()/'.local/share/nimbo-centro'
log=open('/tmp/fotos/isla.log','w')
I=subprocess.Popen(['python3',str(B/'isla.py')],stdout=log,stderr=log,env={**os.environ,'GDK_BACKEND':'wayland'});time.sleep(4)
for k in range(25):subprocess.run(['notify-send','-a','Fallos','Fallo de servicio','Error en el portal'],timeout=5)
subprocess.run(['notify-send','-a','Chat','Ana','hola']);subprocess.run(['notify-send','-a','Chat','Ana','vienes?']);time.sleep(1)
o=subprocess.run('gdbus call --session --dest org.nimbo.Isla --object-path /Isla --method org.nimbo.Isla.Historial',shell=True,capture_output=True,text=True).stdout
print([(r['title'],r['body']) for r in json.loads(ast.literal_eval(o)[0])],'viva',I.poll() is None,flush=True);I.kill()
