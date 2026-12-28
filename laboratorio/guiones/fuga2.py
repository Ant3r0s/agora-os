"""Cambiar de la pieza que tenía KWin a la nueva, reiniciar varias veces y abrir ventanas: sin copias viejas."""
src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
def va(h):
    import workspace,vistas,re;L=Path(vistas.__file__).parent;d=Path('/tmp/fotos')
    log=lambda:(d/'kwin.log').read_text(errors='replace')
    def windows():
        for i in range(2):
            p=subprocess.Popen(['python3','-c',APP.replace('%s','Uno')]);opened(h);T(500);p.kill();p.wait();T(900)
    for f,n in (('gestos',vistas.FINGERS),('vistas',vistas.NAME)):
        for turn in range(4):workspace.unregister(n);workspace.register(n,L/(f+'.qml'),declarative=True);T(400)
    windows();t=log();print('nueva x4: quejas',t.count('ReferenceError'),t.count('TypeError'),[l[-160:] for l in t.splitlines() if '.qml:' in l][-3:])
    print('puestas',[workspace._scripting('isScriptLoaded',n).stdout.strip() for n in (vistas.FINGERS,vistas.NAME)])
    c=Path('/tmp/caja/gestos_control.qml')
    for turn in range(3):workspace.unregister('control');workspace.register('control',c,declarative=True);T(400)
    windows();print('la de antes x3: quejas',log().count('ReferenceError'));return 100
base.go([('',va)])
