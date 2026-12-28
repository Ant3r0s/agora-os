import os
src=open('/tmp/caja/cine1.py').read().replace('import os\nsrc=','src=',1)
a=src.index("def peli(");code=src[:a]
code=code.replace('exec(src[:a]+"""','exec(open("/tmp/caja/isla3.py").read()[:open("/tmp/caja/isla3.py").read().index("isla=I.Isla()")]+"""',1)
code+='''
import cairo
from PIL import Image
def mira(t):
    foto.shot('r','Virtual-0') if False else None
    th=threading.Thread(target=foto.shot,args=('r','Virtual-0'));th.start()
    while th.is_alive():wait(30)
    im=Image.open('/tmp/fotos/r.png').convert('RGB');print(t,[[im.getpixel((x,y))[0] for x in range(946,975,2)] for y in range(0,8)],flush=True)
mira('normal')
q=cairo.ImageSurface(cairo.FORMAT_ARGB32,400,30);isla.paint(None,cairo.Context(q));d=bytes(q.get_data());print('propio',[[tuple(d[y*q.get_stride()+x*4:y*q.get_stride()+x*4+4]) for x in (190,196,200)] for y in range(3)])
isla.dot=lambda *a:None;isla.w.queue_draw();wait(400);mira('sin puntito')
isla.w.hide();wait(400);mira('sin isla')
P.stop_motor();os._exit(0)
""")
'''
open('/tmp/fotos/x.py','w').write(code);exec(code)
