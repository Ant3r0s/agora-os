"""¿KWin relee un .qml cambiado con el mismo nombre? P=mismo|register"""
src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
def va(h):
    import workspace
    d=Path('/tmp/fotos');log=d/'kwin.log'
    def body(n):return 'import QtQuick\nimport org.kde.kwin\nQtObject { Component.onCompleted: console.warn("SOY VERSION %d") }\n'%n
    for n in range(1,4):
        (d/'pieza.qml').write_text(body(n));workspace.register('prueba-pieza',d/'pieza.qml',declarative=True);T(900)
    import re;print('versiones vistas',re.findall(r'SOY VERSION \d',log.read_text(errors='replace')))
    return 100
base.go([('',va)])
