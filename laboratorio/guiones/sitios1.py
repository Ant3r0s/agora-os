src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
def va(h):
    import workspace
    body='import QtQuick\nimport org.kde.kwin\nQtObject { Component.onCompleted: console.warn("VIVA %s") }\n'
    for k,p in enumerate(('/run/user/1000/pz','/tmp/pz','/tmp/fotos/pz',str(Path.home()/'.cache/nimbo-piezas'),str(Path.home()/'.local/state/nimbo/piezas'))):
        d=Path(p);d.mkdir(parents=True,exist_ok=True)
        for low in ('a-1.qml',):
            f=d/low;f.write_text(body%p);i=workspace._start(str(f),'s%d'%k,'loadDeclarativeScript');T(400)
        print(p,os.path.realpath(p),flush=True)
    pid=subprocess.run(['pidof','kwin_wayland'],capture_output=True,text=True).stdout.split();print('kwin',pid,'yo',os.readlink('/proc/self/ns/mnt'))
    try:print(os.readlink(f'/proc/{pid[0]}/ns/mnt'))
    except Exception as e:print(e)
    print([l[:170] for l in Path('/tmp/fotos/kwin.log').read_text(errors='replace').splitlines() if 'VIVA' in l or 'failed' in l]);return 100
base.go([('',va)])
