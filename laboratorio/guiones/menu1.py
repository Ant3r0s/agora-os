"""Alt + F3: el menú de la ventana, con la tecla de verdad."""
src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
def va(h):
    L=os.path.expanduser('~/.local/share/nimbo-centro');S=h.windows[0].output_name
    go=lambda *a:subprocess.Popen(a,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    subprocess.run([os.path.expanduser('~/.local/share/taller/register-kwin-script'),'nimbo-centro-atajos',L+'/atajos.js']);T(700)
    subprocess.run(['python3',L+'/atajos_kde.py']);T(500)
    r=Raton()
    def altf3():
        r.say('k 56');T(60);r.say('k 61');T(60);r.say('l 61');r.say('l 56');T(900)
    r.go(600,300,T);altf3();foto.shot('m0-sin-ventana',S)
    go('/usr/bin/python','-c',APP%('uno','uno','Uno'));T(1500);go('/usr/bin/python','-c',APP%('dos','dos','Dos'));T(2500);print(real(h))
    r.go(400,350,T);r.click();T(500);print('delante',h.facing() and h.facing()[1].get('app'))
    altf3();foto.shot('m1-menu',S)
    from PyQt6.QtWidgets import QApplication
    m=QApplication.activePopupWidget();print('menú',bool(m),m and [a.text() for a in m.actions() if a.text()])
    r.say('k 108');T(60);r.say('l 108');T(200);print('flecha',m and m.activeAction() and m.activeAction().text())
    r.say('k 1');T(60);r.say('l 1');T(500);print('Esc lo cierra',QApplication.activePopupWidget() is None)
    altf3();m=QApplication.activePopupWidget()
    if m:
        a=[x for x in m.actions() if x.text()=='Cerrar'][0];g=m.actionGeometry(a).center();p=m.mapToGlobal(g);r.go(p.x(),p.y(),T);T(200);r.click();T(1800);print('tras Cerrar',list(x.get('app') for x in h.native.clients.values()))
    foto.shot('m2-cerrada',S)
    return 100
base.go([('',va)])
