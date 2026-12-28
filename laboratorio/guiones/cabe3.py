"""Llevar un programa por su cabecera a la otra pantalla, soltarlo arriba del todo, y maximizado."""
src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
def va(h):
    log=open('/tmp/fotos/apps.log','w');env={**os.environ,'QT_QPA_PLATFORM':'','XDG_CURRENT_DESKTOP':'KDE'}
    subprocess.run([str(Path.home()/'.local/share/taller/register-kwin-script'),'nimbo-espacios',str(Path.home()/'.local/share/nimbo-centro/espacios.js')],capture_output=True)
    for w in h.windows:w.page('workspace')
    R=Raton();p=subprocess.Popen(['electron43','--no-sandbox','--ozone-platform=wayland','/tmp/caja/miniapp'],stdout=log,stderr=log,env=env);opened(h);T(3500)
    print('solo, sin que nadie lo pida:',subprocess.run(['gsettings','get','org.gnome.desktop.wm.preferences','button-layout'],capture_output=True,text=True).stdout.strip(),flush=True)
    k=next(iter(h.native.clients))
    def where(n):m=h.native.clients[k];r=real(h).get(k);t=h.native.tiles[m['screen']].get(k);print(f'{n:24}',m['screen'],'grande' if m.get('maxed') else '',r,'en su marco' if t and h.native.fits(r,t) else 'FUERA '+str(t),'cogida',getattr(h.native,'grabbed',None),flush=True)
    def pull(to,n):
        x,y,W,_H=real(h)[k];a=(x+W//2,y+20);R.go(*a,T);R.say('d 272');T(150);R.go(*to(a),T,24,25);T(200);R.say('u 272');T(1500);where(n)
    where('abierta');me=h.native.clients[k]['screen'];o=next(w for w in h.windows if w.output_name!=me).sc.geometry().center();c=next(w for w in h.windows if w.output_name==me).sc.geometry()
    pull(lambda a:(o.x(),o.y()),'a la otra pantalla');pull(lambda a:(c.center().x(),c.center().y()),'de vuelta')
    pull(lambda a:(a[0],c.top()+1),'soltada arriba del todo')
    h.native.maximize(k,True);T(1500);where('maximizada');pull(lambda a:(a[0]+40,a[1]+300),'maximizada y arrastrada');T(1500);where('un rato después')
    x,y,W,_H=real(h)[k];R.go(x+W//2,y+20,T);R.click();T(90);R.click();T(1800);where('doble clic en la suya');bg(lambda:foto.shot('fin',h.native.clients[k]['screen']));p.kill();return 200
base.go([('',va)])
