"""Las capturas del README: ventanas de verdad, datos inventados. P elige la escena. Con GPU=1 KWin cambia el rojo por el azul: lo arregla escaparate.sh."""
src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
H=Path.home();PY='/usr/bin/python';L=base.B;P=os.environ.get('P','portada')
DOC=H/'Documentos/Viaje a Lisboa'
def casa():
    from PIL import Image,ImageDraw
    import random
    random.seed(4);DOC.mkdir(parents=True,exist_ok=True)
    for d in ('Billetes','Mapas','Recetas'):(DOC/d).mkdir(exist_ok=True)
    for i,(a,b,c) in enumerate((('#ff9966','#ff5e62','#40304d'),('#43cea2','#185a9d','#0d2b3e'),('#f7b733','#fc4a1a','#5b1f2e'),('#8e9eff','#e98bd0','#33265c'))):
        im=Image.new('RGB',(1200,800));d=ImageDraw.Draw(im);A,Z=[tuple(int(x[k:k+2],16) for k in (1,3,5)) for x in (a,b)]
        for y in range(800):d.line((0,y,1200,y),fill=tuple(int(A[k]+(Z[k]-A[k])*y/800) for k in range(3)))
        d.ellipse((760,150,930,320),fill='#fff3d6')
        for q in range(3):d.polygon([(0,800)]+[(x,560+q*70+random.randint(-60,40)) for x in range(0,1201,150)]+[(1200,800)],fill=tuple(int(int(c[k:k+2],16)*(1-.22*q)) for k in (1,3,5)))
        im.save(DOC/('Atardecer en Alfama','Mirador','Tranvía 28','Belém')[i].__add__('.jpg'),quality=88)
    (DOC/'Presupuesto.csv').write_text('Concepto,Euros\nTren,84\nHotel,210\nComidas,160\n');(DOC/'Maleta.txt').write_text('Chubasquero\nCargador\nLibro\n')
    (DOC/'Plan.md').write_text('# Lisboa en tres días\n\n## Viernes\n- [x] Llegar a Santa Apolónia\n- [ ] Pasear por Alfama al atardecer\n- [ ] Cenar cerca del mirador\n\n## Sábado\n- [ ] Tranvía 28 a primera hora\n- [ ] Belém y el monasterio\n\n> Llevar calzado cómodo: todo son cuestas.\n\n## Domingo\n- [ ] Mercado de Ribeira\n- [ ] Tren de vuelta a las 18:30\n')
def abre(h,w,*rows):
    n=h.native
    for app,name,argv in rows:
        c=len(n.clients);n.launch({'id':f'org.nimbo.{app}.desktop','name':name,'any_new':True,'argv':[PY,str(L/argv[0]),*argv[1:]]},w)
        for _ in range(90):
            if len(n.clients)>c:break
            T(100)
        T(700)
ARCH=('Archivos','Archivos',('archivos.py','--montar',json.dumps([{'tabs':[str(DOC)],'at':0}])));EDIT=('Editor','Editor',('editor.py',str(DOC/'Plan.md')))
def va(h):
    casa();w=h.windows[0];S=w.output_name;w.page('workspace');T(800);pic=lambda n:bg(lambda:foto.shot(n,S))
    if P in ('portada','juntas'):
        subprocess.Popen([PY,str(L/'isla.py')],stdout=open('/tmp/fotos/isla.log','w'),stderr=subprocess.STDOUT)
    if P=='portada':
        subprocess.Popen([PY,str(H/'.local/share/taller/habitantes.py')],stdout=open('/tmp/fotos/hab.log','w'),stderr=subprocess.STDOUT);T(12000)
        for x in h.windows:bg(lambda:foto.shot('portada-'+x.output_name[-1],x.output_name))
        T(5000)
        for x in h.windows:bg(lambda:foto.shot('portada2-'+x.output_name[-1],x.output_name))
    elif P=='ciudad':
        a=open('/tmp/caja/visita1.py').read();exec(a[a.index('from datetime'):a.index('def va(h):\n')],globals())
        put('aaa','claude-desktop','/w/tienda-online',me(200),use('Agent'));put('aaa','cli','/w/tienda-online',me(100),use('Grep'),sub='k1');put('bbb','cli','/w/facturas',me(90),use('AskUserQuestion'))
        for t in ('Trabajo en Madrid','Trabajo en Valencia','Las facturas van a la carpeta Gastos','Las facturas van a la carpeta Gastos del Escritorio'):m.add(t)
        w.set_city(True);T(9000);h.sleep_on_it();T(2500);h.visitors();T(5000);pic('ciudad');w.open_compa('suenos');T(1500);pic('suenos')
    elif P=='juntas':abre(h,w,ARCH,EDIT);w.pages['workspace'].spread();T(2500);pic('juntas')
    elif P=='cuatro':
        abre(h,w,ARCH,('Reloj','Reloj',('reloj.py',)),('Pizarra','Pizarra',('pizarra.py',)),('Calculadora','Calculadora',('calculadora.py',)))
        h.bridge.Utensilio('zonas');T(1200);pic('zonas-panel');w.zonas and w.zonas.place();T(3000);pic('zonas')
    elif P=='tienda':h.bridge.Utensilio('abre:tienda');T(8000);pic('tienda')
    elif P=='dia':w.page('control');T(3500);pic('tudia');w.page('apps');T(1500);pic('programas')
    print('ventanas',[r.get('title') for r in h.native.clients.values()],flush=True);return 100
base.go([('',va)])
