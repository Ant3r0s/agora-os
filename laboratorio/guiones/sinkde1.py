"""Los apartados nuevos de Ajustes, vistos."""
src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
def va(h):
    import ajustes,casa
    from PyQt6.QtCore import QRect
    from PyQt6.QtGui import QColor
    class Tono:
        rows=[];color=None
        def __getattr__(self,n):return None
    class S:
        windows=[];tono=Tono()
        def beat(self):pass
        def __getattr__(self,n):return lambda *a,**k:None
    w=ajustes.Ventana(S());w.resize(1060,1500);w.show()
    for part in ():
        w.go(part);T(2600 if part!='equipo' else 1800)
        if part=='equipo':w.show_fact('Procesador');T(900)
        b=w.area.verticalScrollBar();b.setValue(b.maximum());T(500);w.grab().save(f'/tmp/fotos/a-{part}.png')
    w.find.setText('zona horaria');T(300);w.grab().save('/tmp/fotos/a-busca.png');w.hide()
    import control_pc;c=control_pc.ControlPC(h.windows[0]);c.resize(1000,900);c.show();T(600);c.grab().save('/tmp/fotos/a-todos.png');print('en KDE',[r['id'] for r in control_pc.rest()]);c.hide()
    import capturas;v=capturas.Ventana(S());v.resize(1060,500);v.show();T(500);v.grab().save('/tmp/fotos/a-capturas.png');v.hide()
    import ajustes_mas;d=ajustes_mas.Pulsa(w,'La terminal que baja',lambda on:print('calla',on));d.show();T(300);d.grab().save('/tmp/fotos/a-pulsa.png')
    from PyQt6.QtCore import Qt
    for k,m in ((Qt.Key.Key_A,Qt.KeyboardModifier.NoModifier),(Qt.Key.Key_Control,Qt.KeyboardModifier.ControlModifier),(Qt.Key.Key_T,Qt.KeyboardModifier.MetaModifier|Qt.KeyboardModifier.ShiftModifier)):
        QTest.keyClick(d,k,m);print('tecla',ajustes_mas.spoken(d.got) if d.got else None,d.show_.text())
    import aparatos_vista,azul;ROWS=[{'path':'/x','name':'Pixel de Ana','pide':True,'espera':True,'codigo':'8F3A 21C0'},{'path':'/y','name':'Tableta','pide':False,'espera':False,'codigo':''}];azul.new_phones=lambda:ROWS;a=aparatos_vista.Bluetooth(h.windows[0])
    if a:
        a.beat.stop();T(900);_=[{'path':'/x','name':'Pixel de Ana','nuevo':True,'pide':True,'espera':True,'codigo':'8F3A 21C0'},{'path':'/y','name':'Tableta','nuevo':True,'pide':False,'espera':False,'codigo':''}];a.resize(420,700);a.show();T(1200);a.grab().save('/tmp/fotos/a-moviles.png')
    return 100
base.go([('',va)])
