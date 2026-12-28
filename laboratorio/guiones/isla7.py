import os
src=open('/tmp/caja/isla3.py').read();a=src.index("shot('punto')")
src=src[:a].replace("import isla as I","import isla as I\nn=[0];_p=I.Isla.paint\ndef pinta(s,*a):n[0]+=1;return _p(s,*a)\nI.Isla.paint=pinta")
exec(src+"""
def est(t):print(f'{t:20} pintadas={n[0]} latido={isla.beat} fuera={getattr(isla,"out","-")} zonas={len(isla.hits)}',flush=True)
est('arranque')
for k in range(3):isla.w.queue_draw();wait(250);est('pedida')
R.go(AN/2,1,wait);wait(500);est('borde');R.go(AN/2,20,wait);wait(500);est('dentro');R.go(AN/2,300,wait);wait(2500);est('ido')
subprocess.Popen(['notify-send','-a','Chat','Ana','hola']);wait(900);est('aviso');wait(8000);est('despues')
P.stop_motor();os._exit(0)
""")
