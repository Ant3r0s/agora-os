import os
src=open('/tmp/caja/isla3.py').read()
a=src.index("say=lambda");b=src.index("R.go(AN/2,10,wait)")
exec(src[:a]+"""
T0=time.monotonic();L=lambda *a:print(round(time.monotonic()-T0,2),*a,flush=True)
P.w.connect('focus-out-event',lambda *_:L('pierde foco'));P.w.connect('button-press-event',lambda _w,e:L('pulsa',e.x,e.y));P.w.connect('enter-notify-event',lambda _w,e:L('entra',e.x,e.y));back.connect('focus-in-event',lambda *_:L('foco al fondo'));back.add_events(Gdk.EventMask.BUTTON_PRESS_MASK);back.connect('button-press-event',lambda *_:L('pulsa el fondo'))
P.open();wait(1500);L('abierto',P.w.is_active());R.go(AN/2,300,wait);L('en',R.at());wait(500);R.click();wait(600);L('sigue',P.is_open())
if not P.is_open():P.open()
wait(1200);R.go(200,620,wait);L('fuera',R.at());R.click();wait(600);L('cerrado',not P.is_open());P.stop_motor();os._exit(0)
""")
