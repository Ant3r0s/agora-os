"""Soltar la cámara en medio y volver a cogerla: sin mover el ratón, y moviéndolo un poco."""
src=open('/tmp/caja/camara2.py').read().split('\ndef va(h):')[0];exec(src)
def va(h):
    w=h.windows[0];w.page('workspace');T(900);o=w.sc.geometry().topLeft();R=Raton();W,H=w.width(),w.height()
    p=subprocess.Popen(['python3','-c',APP.replace('%s','Uno')]);opened(h);ON.touch()
    E=subprocess.Popen(['python3','-u','/tmp/caja/ojo_falso.py'],env={**os.environ,'GDK_BACKEND':'wayland','VER':'1'},stdout=open('/tmp/fotos/ojo.log','w'),stderr=subprocess.STDOUT);T(3500)
    def drag(x,y,n):
        a=cam()['caja'];c=(a[0]+a[2]//2,a[1]+a[3]//2);R.drag(c,(o.x()+x,o.y()+y),T);T(900);print(n,cam(),R.at(),'de',c,flush=True)
    drag(W//2,H//2,'en medio');print('---',flush=True);drag(W-100,H//2,'sin mover');E.kill();p.kill();return 300;a=cam()['caja'];R.go(a[0]+20,a[1]+50,T);T(300);drag(W-100,H//2,'habiendo movido')
    drag(W//2,H//2,'en medio');drag(W//2-200,H//2+20,'sin mover, a otro sitio libre');bg(lambda:foto.shot('suelta',w.output_name));E.kill();p.kill();return 300
base.go([('',va)])
