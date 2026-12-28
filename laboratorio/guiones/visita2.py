"""Lo mismo, solo la ciudad: globos por delante, coste por cuadro y a dos escenas."""
s=open('/tmp/caja/visita1.py').read();a,b=s.split("    R=Raton();sky=")
exec(a+"""    if os.environ.get('Q')=='b':
        w.scene=lambda:'bahia';L.life=__import__('vitral_vida').Life('bahia')
        w.glass.scene='bahia'
    w.open_compa('forasteros');T(1200);bg(lambda:foto.shot('2-lamina',S));w.close_compa('forasteros')
    w.page('control');T(6500);import descubre;descubre.show(w,'ciudad');T(1500);bg(lambda:foto.shot('3-descubre',S))
    return 100
base.go([('',va)])
""")
