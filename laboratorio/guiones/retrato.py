"""Versión de vistas.qml que se retrata cuando se le pide: en la caja no se puede capturar la pantalla."""
import workspace
from pathlib import Path
def install():
    q=(Path.home()/'.local/share/nimbo-centro/vistas.qml').read_text()
    q=q.replace("        night = !!m.noche\n","        night = !!m.noche\n        if (m.foto) { console.warn('VENTANA', board.visible, board.x, board.y, board.width, board.height, '|', plate.visible, plate.x, plate.y, plate.width, plate.height); (m.clase === 'vista' ? carta : plaquita).grabToImage(r => r.saveToFile('/tmp/fotos/' + m.foto + '.png')); return }\n",1)
    q=q.replace("            width: board.width; height: board.height\n            radius: 20","            id: carta\n            width: board.width; height: board.height\n            radius: 20",1)
    q=q.replace("            width: plate.width; height: plate.height\n            radius: 12\n            color: root.night ? '#f40c2230'","            id: plaquita\n            width: plate.width; height: plate.height\n            radius: 12\n            color: root.night ? '#f40c2230'",1)
    assert 'grabToImage' in q and q.count('id: carta')==1 and q.count('id: plaquita')==1 and 'Timer {' not in q
    p=Path('/tmp/vistas_retrato.qml');p.write_text(q);workspace.unregister('nimbo-vistas');workspace.register('nimbo-vistas',p,declarative=True)
