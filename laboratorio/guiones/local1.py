"""Tu día con la IA local: la pregunta entra desde la página y llega a las manos del escritorio."""
src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
def va(h):
    w=h.windows[0];S=w.output_name
    got=h.hands(h.sesion('centro'));print('manos',sorted(got));print('sistema',got['sistema']());print('marcha',got['marcha']())
    w.page('control');T(800);w.choose_brain('local');T(500);print('motor',h.route)
    s=h.sesion('centro')
    for q in ('Qué puedes hacer?','¿Hay actualizaciones?','hazme una web'):
        s.send(q,route='local');T(2500)
    import nimbo_agente as ag
    print([ (r['rol'],r['text'][:90]) for r in ag.transcript(s.conv['id'])]);w.page('chat');T(1200);bg(lambda:foto.shot('1-local',S))
    return 100
base.go([('',va)])
