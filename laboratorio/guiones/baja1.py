src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
def va(h):
    import subprocess,os
    from PyQt6.QtDBus import QDBusConnection
    L=os.path.expanduser('~/.local/share/nimbo-centro')
    subprocess.Popen([os.path.expanduser('~/.local/share/taller/register-kwin-script'),'nimbo-espacios',L+'/espacios.js'])
    p=subprocess.Popen(['/usr/bin/python',L+'/terminal.py','--baja'],stdout=open('/tmp/fotos/term.log','w'),stderr=subprocess.STDOUT);T(3500)
    r=Raton()
    def teclea(t):
        KEY=dict(zip('qwertyuiopasdfghjklzxcvbnm',[*range(16,26),*range(30,39),*range(44,51)]))
        for ch in t:
            c=({' ':57,'\n':28}.get(ch) or KEY[ch]);r.say('k %d'%c);T(25);r.say('l %d'%c);T(25)
    call=lambda m:subprocess.run(['busctl','--user','call','org.nimbo.Terminal','/Terminal','org.nimbo.Terminal',m],capture_output=True,text=True)
    teclea('echo hola\n');T(900);foto.shot('uno',h.windows[0].output_name)
    print('estado sin ella',call('Estado').stdout);print('quita',call('Baja'));T(500);foto.shot('dos',h.windows[0].output_name)
    call('Baja');T(120);foto.shot('cae',h.windows[0].output_name);T(700);teclea('pwd\n');T(700);foto.shot('tres',h.windows[0].output_name)
    print('viva',p.poll())
    r.go(300,700,T);r.click();T(500);teclea('zz');T(400);foto.shot('cuatro',h.windows[0].output_name)
    teclea('exit\n');r.go(600,200,T);r.click();T(300);teclea('exit\n');T(1500);print('al salir',p.poll());print(open('/tmp/fotos/term.log').read()[-1500:])
    return 200
base.go([('',va)])
