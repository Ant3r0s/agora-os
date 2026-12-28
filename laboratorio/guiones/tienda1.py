"""La Tienda, vista: portada, búsqueda, ficha, instalar de mentira, quitar, estrecha."""
src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
def va(h):
    import tienda,tienda_motor as m,vitral_iconos as ic,casa
    print('icono propio',ic.glass('org.nimbo.Tienda'),ic.glass('org.nimbo.Discos'))
    calls=[]
    def fake(row,origin,tell):
        for k in range(8):tell(k/8,'Descargando' if k<5 else 'Colocándolo');time.sleep(.25)
        return row['app']
    m.install=fake;m.remove=lambda row,tell:(_ for _ in ()).throw(m.No('Lo necesita «otro», que se quedaría sin funcionar.'))
    real_hub=casa.hub_call;casa.hub_call=lambda *a:calls.append(a)
    class S:
        windows=[];app=None
        class tono:
            rows=[];color=None
            def __getattr__(s,n):return None
        tono=tono()
        def beat(self):pass
        def launch(self,r):print('abre',r['app'])
        def pin(self,r):print('barra',r['app'])
        def __getattr__(self,n):return lambda *a,**k:None
    s=S();s.cat=m.Catalogo();s.work=tienda.Obra(s)
    w=tienda.Ventana(s);s.windows=[w];w.resize(1100,740);w.show();T(200)
    t=time.time();s.cat.load();print('carga',round(time.time()-t,2),len(s.cat.rows));w.loaded();T(4500);w.grab().save('/tmp/fotos/t-portada.png')
    w.go('Game');T(2500);w.grab().save('/tmp/fotos/t-juegos.png')
    w.find.setText('dibujar');T(2500);w.grab().save('/tmp/fotos/t-busca.png');print(w.hint.text())
    r=s.cat.by['org.inkscape.inkscape'];w.open_card(r);T(5000);w.grab().save('/tmp/fotos/t-ficha.png');print('fotos',len(w.card.show_.shots))
    print('plan',type(w.card.plan).__name__,str(w.card.plan)[:200])
    if not isinstance(w.card.plan,dict):w.card.plan={'baja':1000,'con':[],'todos':['x']}
    s.work.add(r,'sistema',True);T(1200);w.grab().save('/tmp/fotos/t-pone.png');T(3500);w.grab().save('/tmp/fotos/t-puesto.png');print('llama',calls,'en curso',s.work.job)
    s.work.add(s.cat.by['org.kde.krita'],'sistema',False);T(1500);w.grab().save('/tmp/fotos/t-no.png')
    w.go('puestos');T(3000);w.resize(560,700);T(1500);w.grab().save('/tmp/fotos/t-estrecha.png')
    return 100
base.go([('',va)])
