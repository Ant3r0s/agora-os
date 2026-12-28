import os
src=open('/tmp/caja/isla3.py').read();a=src.index("shot('punto')");exec(src[:a]+"""
n=[0];_p=isla.w.queue_draw
def est(t):print(f'{t:34} fuera={isla.out} k={isla.presence():.2f} latido={isla.beat} zonas={[tuple(int(v) for v in h[:4])+(h[4],) for h in isla.hits]}',flush=True)
est('al arrancar');shot('1nada');R.go(AN/2,300,wait);wait(300)
R.go(AN/2,0,wait);wait(500);print(R.at());est('raton en el borde');shot('2borde')
R.go(AN/2,20,wait);wait(500);est('raton dentro');R.go(AN/2,300,wait);wait(500);est('recien ido');wait(1500);est('luego');shot('3escondida')
subprocess.Popen(['notify-send','-a','Chat','Ana','hola']);wait(900);est('aviso');shot('4aviso');wait(9000);est('tras el aviso')
I.camera_users=lambda *_:['Zoom'];isla.watch_camera();wait(6500);est('con camara');shot('5camara');I.camera_users=lambda *_:[];isla.watch_camera();wait(6000);est('sin camara')
R.go(AN/2,0,wait);wait(400);R.click();wait(900);print('abre',P.is_open());P.close();wait(2500);est('cerrada')
isla.focus(*isla.where().unpack()[:2],True);wait(900);print('completa visible',isla.w.get_visible());isla.focus(*isla.where().unpack()[:2],False);wait(900);est('vuelve')
print('errores',len(bad),flush=True);P.stop_motor();os._exit(0)
""")
