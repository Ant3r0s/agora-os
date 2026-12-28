import os
src=open("/tmp/caja/isla3.py").read();a=src.index("shot('punto')")
exec(src[:a]+"""
import isla as M

def est(t):print(f'{t:26} sale={isla.out} hits={[(h[4],h[5]) for h in isla.hits]} panel={P.is_open()} latido={isla.beat}',flush=True)
for h in ('dia','tarde','noche'):
    M.hour=lambda h=h:h;isla.watch_hour();wait(300);shot('hora-'+h)
est('quieta');R.go(AN/2,10,wait);wait(400);est('encima');shot('encima');R.go(AN/2,300,wait);wait(1300);est('se va')
isla.camera=[];isla.lights(['Zoom'],['Zoom']);
for k in range(6):wait(45);shot(f'crece-{k}')
est('camara');wait(5200);est('camara, recogida');shot('recogida');isla.lens.now=lambda:['Zoom']
isla.lights([],[]);wait(600)
R.go(AN/2,10,wait);R.click();wait(700);est('pulsado sin musica');shot('panel');P.close();wait(500);est('cerrado')
isla.music.rows['x']={'status':'Playing','title':'Una canción','artist':'Alguien','art':'','track':'','long':200,'at':20,'when':time.monotonic(),'seek':False,'next':True,'back':True,'heard':time.monotonic()}
isla.music.settle();wait(700);est('cambia la cancion');shot('cancion');R.go(AN/2,400,wait);wait(5200);est('cancion, recogida');shot('con-musica')
R.go(AN/2,10,wait);R.click();wait(130);shot('mandos-a');wait(700);est('pulsado con musica');shot('mandos');R.go(AN/2,500,wait);wait(7500);est('se recoge sola')
n=[0];_p=I.Isla.paint;isla.w.connect('draw',lambda *a:n.__setitem__(0,n[0]+1) or False);wait(3000);print('pintadas en 3 s, quieta y con musica',n[0])
subprocess.Popen(['notify-send','-a','Chat','Ana','hola']);wait(900);est('aviso');shot('aviso');wait(9000);est('aviso ido')
isla.focus(0,0,True)
for t in ('uno','dos','tres'):subprocess.Popen(['notify-send','-a','Chat',t,'hola']);wait(150)
wait(500);print('a pantalla completa: a la vista',len(isla.book.live),'visible',isla.w.get_visible());subprocess.Popen(['notify-send','-u','critical','Batería','Queda poca']);wait(700);print('urgente',[r['title'] for r in isla.book.live],isla.w.get_visible())
[isla.leave(r['id'],2) for r in list(isla.book.live)];wait(500);isla.focus(0,0,False);wait(700);print('al salir',[(r['title'],r['body']) for r in isla.book.live]);shot('resumen')
P.stop_motor();print('errores',len(bad),flush=True);os._exit(0)
""")
