"""¿Quedan copias viejas de gestos y vistas oyendo dentro de KWin? P=viejo usa la copia de ANTES (git HEAD)."""
src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
def va(h):
    L=os.path.expanduser('~/.local/share/nimbo-centro');X=os.path.expanduser('~/.local/share/taller/register-kwin-script')
    import shutil
    import workspace,vistas;WHO={'gestos':vistas.FINGERS,'vistas':vistas.NAME}
    d='/tmp/caja' if os.environ.get('P')=='viejo' else L
    for f,n in WHO.items():
        for turn in range(4):
            workspace.unregister(n)
            print(f,turn,workspace.register(n,Path(f'{d}/{f}{"_antes2" if d!=L else ""}.qml'),declarative=True));T(500)
    print('MARCA',flush=True);subprocess.run('echo MARCA >> /tmp/fotos/marca',shell=True)
    print('errores antes',open('/tmp/fotos/kwin.log',errors='replace').read().count('ReferenceError'))
    for i in range(3):
        w=subprocess.Popen([sys.executable,'-c',APP%('uno%d'%i,'uno','Uno')],start_new_session=True);T(2200);os.killpg(w.pid,15);T(900)
    t=open('/tmp/fotos/kwin.log',errors='replace').read()
    print('errores despues',t.count('ReferenceError'),t.count('TypeError'),[x[-150:] for x in t.splitlines() if '.qml:' in x][-4:])
    return 100
base.go([('',va)])
