from base import *
import json
from PyQt6.QtCore import QMimeData,QUrl
from PyQt6.QtGui import QImage,QColor,QDropEvent
H=Path.home();a=H/'uno.txt';a.write_text('hola');b=H/'Dos cosas';b.mkdir(exist_ok=True);f=H/'foto.png';i=QImage(300,200,QImage.Format.Format_RGB32);i.fill(QColor('#ff8f6b'));i.save(str(f))
def prueba(hub):
    import bandeja as B
    t=hub.tray();print('orillas',{k:(w.width(),w.isVisible(),w.layer if hasattr(w,'layer') else '') for k,w in t.edges.items()},'rota',t.dead)
    m=QMimeData();m.setUrls([QUrl.fromLocalFile(str(a)),QUrl.fromLocalFile(str(b))])
    e=t.edges[next(iter(t.edges))]
    e.dropEvent(QDropEvent(QPointF(1,5),Qt.DropAction.CopyAction|Qt.DropAction.MoveAction,m,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier));QTest.qWait(200)
    print('dentro',[r['name'] for r in t.pile.rows],'abierta',bool(t.pane),'orilla',e.width())
    m=QMimeData();m.setText('Una frase copiada\nde otro programa');print('texto',t.take(B.read(m)))
    m=QMimeData();m.setText('https://agora.es/algo?x=1');t.take(B.read(m))
    m=QMimeData();m.setImageData(i);t.take(B.read(m));m=QMimeData();m.setUrls([QUrl.fromLocalFile(str(a))]);print('repetido',t.take(B.read(m)));QTest.qWait(200);print('aviso',t.pane.note.text())
    p=B.pack(t.pile.rows);print('fuera',[u.fileName() for u in p.urls()],p.text()[:50].replace('\n','|'))
    print('uno texto',B.pack([t.pile.rows[2]]).formats(),'foto',B.pack([t.pile.rows[4]]).hasImage())
    QTest.qWait(300);t.pane.grab().save('/tmp/fotos/cristal.png');e.grab().save('/tmp/fotos/orilla.png')
    print('alto',t.pane.height(),[x['kind'] for x in json.loads(B.BOOK.read_text())['hay']])
    t.copy();print('copiado',len(QApplication.clipboard().mimeData().urls()))
    t.drop(t.pile.rows[0]['id']);print('original sigue',a.exists());t.empty();QTest.qWait(200);t.pane.grab().save('/tmp/fotos/vacia.png');print('vacía',len(t.pile.rows),t.pane.undo.isVisibleTo(t.pane));t.back();print('vuelve',len(t.pile.rows))
    hub.bridge.Locked(True);print('bloqueo',len(t.edges),t.pane);hub.bridge.Locked(False);print('desbloqueo',len(t.edges))
    hub.bridge.Utensilio('bandeja');print('atajo abre',bool(t.pane));hub.bridge.Utensilio('bandeja');print('y cierra',t.pane is None)
    t.ask('local') if False else None
    t.open(auto=True);QTest.qWait(1300);print('se va sola',t.pane is None)
def hiloo(hub):
    import hilo
    print('apunta',hilo.note(a,'web','La página','https://web.es/p'),hilo.note(f,'web','La página','https://web.es/p'));c=H/'Dos cosas/otro.txt';a.rename(c)
    print('sigue',[hilo.said(r) for r in hilo.tell(c)],'hermanos',hilo.same(hilo.tell(c)[0],c)==[str(f)]);print('limpia',hilo.clean('https://u:p@x.es:8/a?token=1#z'))
    c.unlink();c.write_text('nuevo');print('otro en su sitio',[hilo.said(r) for r in hilo.tell(c)]);hilo.forget(f);print('olvida',hilo.tell(f))
go([('',prueba),('',hiloo),('mesa',lambda h:h.tray().open() and 700)])
