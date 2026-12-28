"""La Tienda arrancada como de verdad, y un programa nuevo que aparece solo en el menú."""
src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
def va(h):
    L=os.path.expanduser('~/.local/share/nimbo-centro');S=h.windows[0].output_name
    log=open('/tmp/fotos/t.log','w')
    h.bridge.Utensilio('abre:tienda');T(6000);print(real(h));foto.shot('real1',S)
    subprocess.run(['/usr/bin/python',L+'/tienda.py','appstream:org.kde.krita'],stdout=log,stderr=log,timeout=15);T(4000);foto.shot('real2',S)
    subprocess.run(['/usr/bin/python',L+'/tienda.py','busca','ajedrez'],stdout=log,stderr=log,timeout=15);T(1500);foto.shot('real3',S)
    w=h.windows[0];w.page('apps');T(500);n=len(w.installed)
    d=os.path.expanduser('~/.local/share/applications/');os.makedirs(d,exist_ok=True)
    open(d+'org.prueba.nuevo.desktop','w').write('[Desktop Entry]\nType=Application\nName=Recién Puesto\nExec=/usr/bin/true\nIcon=accessories-calculator\n');T(4500)
    print('antes',n,'después',len(w.installed),'en la lista',[w.apps.item(i).text() for i in range(w.apps.count()) if 'Reci' in w.apps.item(i).text()])
    os.unlink(d+'org.prueba.nuevo.desktop');T(4500);print('quitado',len(w.installed))
    import propios;print('discover →',propios.ours({'id':'x','argv':['plasma-discover']})['id'])
    return 100
base.go([('',va)])
