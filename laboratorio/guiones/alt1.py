"""Alt+Tab de verdad (teclado simulado), Windows+flechas, Windows+D. P=una para una sola ventana."""
src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
import shutil
K={'alt':56,'tab':15,'meta':125,'izq':105,'der':106,'arr':103,'aba':108,'d':32,'mayus':42,'ctrl':29,'t':20,'uno':2,'v':47,'cinco':6}
def va(h):
    L=Path.home()/'.local/share';A=L/'nimbo-centro';d=L/'kwin/tabbox/agora';shutil.rmtree(d,ignore_errors=True);shutil.copytree(A/'kwin_cambiar',d)
    for k,v in (('LayoutName','agora'),('HighlightWindows','false')):subprocess.run(['kwriteconfig6','--file','kwinrc','--group','TabBox','--key',k,v])
    subprocess.run(['busctl','--user','call','org.kde.KWin','/KWin','org.kde.KWin','reconfigure'])
    for n,f in (('nimbo-espacios','espacios.js'),('nimbo-centro-atajos','atajos.js')):print(n,subprocess.run([str(L/'taller/register-kwin-script'),n,str(A/f)],capture_output=True,text=True).stderr[-200:],flush=True)
    r=subprocess.run(['python3',str(A/'atajos_kde.py')],capture_output=True,text=True);print('reparto',r.returncode,r.stderr[-300:],(Path.home()/'.config/nimbo/atajos-kde.json').read_text()[:200] if (Path.home()/'.config/nimbo/atajos-kde.json').exists() else '-',flush=True)
    w=h.windows[0];w.page('workspace');T(600);v=w.pages['workspace'];R=Raton();ps=[]
    names=['Uno'] if os.environ.get('P')=='una' else ['Uno','Dos','Tres']
    for i,n in enumerate(names):ps.append(subprocess.Popen(['python3','-c',APP.replace('%s',n)]));opened(h,i+1)
    def tell(n,shot=False):
        r=real(h);print(f'{n:26}',{h.native.clients[k]['title']+(' baja' if m.get('low') else ' grande' if m.get('maxed') else ''):r.get(k) for k,m in h.native.clients.items() if k in v.shown() or m.get('low')},'activa',(h.native.clients.get(v.current_id()) or {}).get('title'),'esp',v.space,flush=True)
        if shot:bg(lambda:foto.shot(n.replace(' ','-'),w.output_name))
    def combo(*ks):
        for k in ks:R.say('k %d'%K[k]);T(40)
        for k in reversed(ks):R.say('l %d'%K[k]);T(40)
        T(1300)
    tell('inicio')
    if len(names)>1:
        key=next(k for k,m in h.native.clients.items() if m['title']=='Uno');h.native.minimize(key);T(900)
        R.say('k 56');T(60);R.say('k 15');T(30);R.say('l 15');T(700);bg(lambda:foto.shot('alt-tab-1',w.output_name));R.say('k 15');T(30);R.say('l 15');T(400);bg(lambda:foto.shot('alt-tab-2',w.output_name));R.say('l 56');T(1500);tell('alt tab tab')
        combo('alt','tab');tell('alt tab')
        combo('meta','izq');v.spread();T(1200);tell('repartidas');combo('meta','der');tell('meta derecha',True);combo('meta','arr');tell('meta arriba',True)
    else:
        for ks in (('izq',),('izq',),('izq',),('arr',),('der',),('der',),('arr',),('aba',),('aba',)):combo('meta',*ks);tell('meta '+ks[0])
    combo('meta','d');tell('meta d',True);combo('meta','d');tell('meta d otra vez')
    combo('meta','ctrl','der');tell('espacio siguiente');combo('meta','ctrl','izq');tell('espacio anterior')
    if len(names)>1:
        combo('meta','d');print('barra',[r[0] for r in w.app_items() if isinstance(r,tuple)]);combo('meta','cinco');tell('meta 5')
        combo('meta','v');print('tras meta v, página',w.here())
    print('kwin vivo',subprocess.run(['pgrep','-c','-x','kwin_wayland'],capture_output=True,text=True).stdout.strip())
    for p in ps:p.kill()
    return 200
base.go([('',va)])
