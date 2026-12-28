"""Grabar de verdad: portal, permiso, vídeo. P=zona|pantalla|ventana"""
src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
def va(h):
    L=os.path.expanduser('~/.local/share/nimbo-centro');W=os.environ.get('P') or 'zona'
    os.environ['XDG_CURRENT_DESKTOP']='KDE';os.environ['XDG_SESSION_TYPE']='wayland'
    subprocess.run(['dbus-update-activation-environment','WAYLAND_DISPLAY','XDG_CURRENT_DESKTOP','XDG_SESSION_TYPE','XDG_RUNTIME_DIR','QT_QPA_PLATFORM'])
    import propios
    for f,t in propios.pieces().items():
        if 'portal' in str(f):f.parent.mkdir(parents=True,exist_ok=True);f.write_text(t);print('pone',f.name)
    subprocess.run(['busctl','--user','call','org.freedesktop.DBus','/org/freedesktop/DBus','org.freedesktop.DBus','ReloadConfig'])
    log=open('/tmp/fotos/g.log','w');go=lambda *a:subprocess.Popen(a,stdout=log,stderr=subprocess.STDOUT)
    for x in ('pipewire','wireplumber','pipewire-pulse'):go(x);T(500)
    go('/usr/bin/python',L+'/isla.py');T(2500)
    r=Raton();r.go(700,400,T)
    if W=='ventana':subprocess.Popen([os.path.expanduser('~/.local/share/taller/register-kwin-script'),'nimbo-espacios',L+'/espacios.js']);T(600);go('/usr/bin/python','-c',APP%('uno','uno','Uno'));T(3000);print(real(h))
    p=go('/usr/bin/python',L+'/grabar.py',W);S=h.windows[0].output_name
    if W=='zona':
        T(2500);foto.shot('1selector',S);r.go(200,200,T);r.say('d 272');T(80);r.go(420,320,T);r.go(600,500,T);r.say('u 272');T(200)
    T(3500);foto.shot('2permiso',S);print('sigue',p.poll())
    if os.environ.get('Q'):
        for xy in os.environ['Q'].split(';'):
            r.go(*map(int,xy.split(',')),T);r.click();T(700)
    T(2500);foto.shot('3grabando',S);r.go(300,300,T);T(400);r.go(500,450,T);T(1500);print('sigue',p.poll())
    print(subprocess.run(['busctl','--user','call','org.nimbo.Grabar','/Grabar','org.nimbo.Grabar','Para'],capture_output=True,text=True));T(2500)
    foto.shot('4fin',S);print('acaba',p.poll())
    import glob
    for f in glob.glob(os.path.expanduser('~/*/Grabaciones/*')):
        print(f);print(subprocess.run(['ffprobe','-v','error','-show_entries','stream=codec_name,width,height,avg_frame_rate,duration','-of','csv',f],capture_output=True,text=True).stdout)
        subprocess.run(['ffmpeg','-v','error','-y','-sseof','-1','-i',f,'-frames:v','1','/tmp/fotos/5video.png'])
    print('--- otra vez, ya con permiso')
    q=go('/usr/bin/python',L+'/grabar.py','pantalla');T(2200);r.go(200,600,T);foto.shot('6sin-preguntar',S);T(1500);q2=go('/usr/bin/python',L+'/grabar.py','pantalla');T(2500);print('la misma tecla la acaba',q.poll(),q2.poll())
    for f in sorted(glob.glob(os.path.expanduser('~/*/Grabaciones/*'))):print(f,os.path.getsize(f),subprocess.run(['ffprobe','-v','error','-show_entries','stream=codec_name,width,height,duration','-of','csv',f],capture_output=True,text=True).stdout.split())
    print(open(os.path.expanduser('~/.config/nimbo/grabar.json')).read()[:60] if os.path.exists(os.path.expanduser('~/.config/nimbo/grabar.json')) else 'sin permiso guardado')
    return 200
base.go([('',va)])
