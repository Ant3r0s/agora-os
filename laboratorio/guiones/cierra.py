exec(open('/tmp/caja/mesa.py').read().split('def keep(h)')[0])
def shut(h):
    from bridge import run
    q=lambda:[x for x in run('return workspace.windowList().map(w=>[String(w.internalId).slice(1,6),String(w.caption),w.closeable]);') if 'Virtual' not in x[1]]
    print('antes',q());old=h.submit
    def spy(n,f,**k):
        def g():
            try:r=f();print('  hecho',n[:20],r,flush=True);return r
            except Exception as e:print('  FALLA',n[:20],type(e).__name__,e,flush=True);raise
        return old(n,g if n.startswith('native-close') else f,**k)
    h.submit=spy
    for k in list(h.native.clients):h.native.close(k)
    QTest.qWait(3500);print('después',q());print('claves',[(k[1:6],m['title']) for k,m in h.native.clients.items()]);return 100
base.go([("0",lambda h:1500),("1",start),("3",shut)],500)
