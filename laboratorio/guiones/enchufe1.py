"""Enchufar y desenchufar una pantalla muchas veces, recogiendo la basura con un contexto gráfico activo."""
src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
def va(h):
    import gc,json,vitral
    ids=[o['name'] for o in json.loads(subprocess.run(['kscreen-doctor','-j'],capture_output=True,text=True).stdout)['outputs']]
    for n in range(5):
        subprocess.run(['kscreen-doctor',f'output.{ids[-1]}.disable'],capture_output=True);T(1700)
        g=[x for w in h.windows for x in w.findChildren(vitral.GLGlass) if x.context()]
        g[0].makeCurrent();print(n,'vidrios',len(g),'recogidos',gc.collect(),flush=True);g[0].doneCurrent()
        subprocess.run(['kscreen-doctor',f'output.{ids[-1]}.enable'],capture_output=True);T(1900);print('ventanas',len(h.windows),'texturas',len(vitral.HELD),flush=True)
    bg(lambda:foto.shot('fin',h.windows[-1].output_name));return 200
base.go([('',va)])
