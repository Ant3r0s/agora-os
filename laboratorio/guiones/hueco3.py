"""El ajuste, por la sección Aspecto; maximizar y volver, ciudad, página al lado y despejar con la barra encogida."""
src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
def va(h):
    w=h.windows[0];w.page('workspace');T(900);v=w.pages['workspace']
    p=subprocess.Popen(['python3','-c',APP.replace('%s','Uno')]);opened(h);v.roomy(True);T(1000);k=v.current_id()
    h.native.maximize(k);T(1500);print('maximizada',w.covered()==k,w.slim,real(h)[k]);h.native.maximize(k,False);T(1500);tell(h,w,'a restaurada')
    w.set_city(True);T(1200);print('ciudad',w.slim,w.dock.high);w.set_city(False);T(1200);print('vuelta',w.slim,w.dock.high)
    w.open_compa('claude');T(1500);tell(h,w,'b con Claude al lado');w.close_compa('claude');T(900)
    if len(h.windows)>1:h.vigia.here=h.windows[1].output_name
    w.clear_out(True);T(900);print('despejada',w.cleared);w.clear_out(False);T(900);tell(h,w,'c vuelve de despejar')
    print('guardado',(Path.home()/'.config/nimbo/hueco.json').read_text(),'recuerda',h.native.insets)
    v.set_size([200,80,200,120],(0,0));v.arranged();T(1200);tell(h,w,'d centrada');v.edge_drop();print('recuerda',h.native.insets)
    h.native.save();import espacios;n=espacios.Native(h);print('al reiniciar',n.insets==h.native.insets and bool(n.insets))
    p.kill();T(1500);print('cerrada',w.slim,w.dock.high);h.native.save();print('olvidada',h.native.insets)
    import ajustes;P=ajustes.Programa if hasattr(ajustes,'Programa') else None;print('Ajustes carga',bool(P));return 100
base.go([('',va)])
