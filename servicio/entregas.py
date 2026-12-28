"""Entregables locales sin ejecutar marcado ni instrucciones del modelo."""
import csv,datetime,json,random,re,subprocess,tempfile,textwrap,urllib.request,uuid
from html import escape
from pathlib import Path
from city_core import fold
from forja import project_path

pattern=r'(?:haz(?:me)?|crea(?:me)?|genera(?:me)?|prepara(?:me)?|dibuja|diseña) (?:un |una |el |la )?(gr[aá]fic[oa]|comparativa|esquema|informe|imagen|v[ií]deo|ilustraci[oó]n)\s+(?:de |sobre |con )?(.+)'
NOUN=r'(?:gr[aá]fic[oa]|comparativa|esquema|informe|imagen|v[ií]deo|ilustraci[oó]n)'

def normaliza(text):
    """Acerca frases naturales («¿puedes crear...?», «quiero un...», «necesito que generes...»)
    a la forma imperativa que entiende `pattern`, sin tocar el formato ya soportado."""
    text=re.sub(r'^¿\s*','',text,flags=re.I)
    text=re.sub(r'^(?:puedes|podr[ií]as|quieres)\s+',"",text,flags=re.I)
    text=re.sub(r'^(?:quiero|necesito|quisiera)(?:\s+que)?\s+(?:me\s+)?',"",text,flags=re.I)
    text=re.sub(r'^hacer\b','haz',text,flags=re.I)
    text=re.sub(r'^hagas\b','haz',text,flags=re.I)
    text=re.sub(r'^(crear|generar|preparar|dibujar)\b',lambda m:m[1][:-1],text,flags=re.I)
    text=re.sub(r'^dise[nñ]ar\b','diseña',text,flags=re.I)
    text=re.sub(r'^(crees|generes|prepares|dibujes)\b',lambda m:m[1][:-2]+'a',text,flags=re.I)
    text=re.sub(r'^dise[nñ]es\b','diseña',text,flags=re.I)
    if re.match(rf'^(?:un|una|el|la)\s+{NOUN}\b',text,re.I):
        text='crea '+text
    return text.rstrip(' ?¿').rstrip()

def pedido(text):
    text=text.strip()
    if re.search(r'\b(proyecto|script|carpeta|programa)\b',text,re.I):
        return None
    return re.fullmatch(pattern,normaliza(text),re.I|re.S)

def redactar(kind,title):
    from assistant import Engine,Signals,preferred_model
    engine=Engine(Signals())
    try:
        engine.load_model(preferred_model())
        schema=dict(type='object',properties={'puntos':dict(type='array',items=dict(type='string'),minItems=3,maxItems=5)},required=['puntos'],additionalProperties=False)
        msg='Escribe en español un '+kind+' breve. Devuelve de 3 a 5 puntos útiles y concretos de máximo 95 caracteres por punto. No recomiendes comandos, cambios de configuración ni acciones de riesgo. Evita cifras sin fuente, markdown y encabezados. Tema: '+title
        req=engine.request(dict(messages=[dict(role='user',content=msg)],max_tokens=520,temperature=.25,response_format=dict(type='json_schema',json_schema=dict(name='ficha',schema=schema))))
        with urllib.request.urlopen(req,timeout=170) as response:
            points=json.loads(json.load(response)['choices'][0]['message']['content'])['puntos']
        if not 2<=len(points)<=6 or not all(isinstance(p,str) and p.strip() for p in points):raise ValueError('Respuesta incompleta.')
        return points
    finally:engine.terminate(engine.server)

def label(x,y,s,size=23,color='#17314d',weight=500):
    return f'<text x="{x}" y="{y}" font-family="Noto Sans" font-size="{size}" fill="{color}" font-weight="{weight}">{escape(str(s))}</text>'
def rect(x,y,w,h,c,r=12):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}"/>'
def scene(title,t):
    rng=random.Random(title.casefold())
    night=bool(re.search('noche|nocturn|luna|estrella|espacio',title,re.I))
    top,bottom,sun=('#111337','#7365ad','#efffff') if night else ('#3389b5','#ffd69c','#fff0bc')
    out=f'<defs><linearGradient id="a" x2="0%" y2="100%"><stop stop-color="{top}"/><stop offset="1" stop-color="{bottom}"/></linearGradient></defs>'+rect(0,0,1280,720,'url(#a)',0)
    x=rng.randint(310,970)
    out+=f'<circle cx="{x}" cy="{246-t*46}" r="91" fill="{sun}"/>'
    for i in range(78 if night else 7):
        a,b=rng.randrange(1280),rng.randrange(320)
        out+=f'<ellipse cx="{(a+t*60)%1280}" cy="{b}" rx="{2 if night else 95}" ry="{2 if night else 9}" opacity=".49" fill="white"/>'
    for n,c in enumerate(['#6376a4','#345477','#123653']):
        dx=-t*(n+1)*30
        for a in range(-200,1600,80):
            y=430+90*n-rng.randint(15,159)
            if 'ciudad' in title.lower():
                out+=rect(a+dx,y,82,720-y,c,1)
                for k in range(3):out+=rect(a+dx+14+k*20,y+24,7,12,sun,1)
            else:out+=f'<path fill="{c}" d="M {a+dx-160} 720 L {a+dx} {y} l 220 {720-y} Z"/>'
    return out

def crear(text,report):
    mode,body=pedido(text).groups()
    kind=fold(mode)
    title,sep,data=body.strip(' .:').partition(':')
    if not title or len(title)>75:raise ValueError('Indica un título de hasta 75 caracteres. Pon los datos tras dos puntos.')
    movie=kind=='video'
    art=movie or kind in ('imagen','ilustracion')
    if art and not re.search('ciudad|urbano|montaña|montana|monte|sierra|paisaje|cordillera',title,re.I):
        raise ValueError('Puedo ilustrar montañas o una ciudad, de día o noche. Prueba «Genera un vídeo de ciudad nocturna».')
    rows=[]
    draft=False
    if not art:
        if not sep and kind in ('grafica','grafico','comparativa'):
            split=re.split(r'\s+con\s+',title,maxsplit=1,flags=re.I)
            if len(split)==2 and re.search(r'\d',split[1]):title,data=split
        rows=[v.strip() for v in re.split(r',(?!\d)\s*|;|\n|\s+y\s+',data) if v.strip()]
        if not rows:
            if kind.startswith('grafic'):raise ValueError('Faltan datos. Prueba «Crea una gráfica de ventas: Enero 20, Febrero 35».')
            report('Redactando el borrador local…')
            rows=redactar(kind,title)
            draft=True
        numbers=[re.fullmatch(r'(.{1,27}?)\s+([0-9]{1,9}(?:[.,]\d{1,3})?)',r) for r in rows]
        bars=not draft and all(numbers) and kind in ('grafica','grafico','comparativa')
        if not bars and kind.startswith('grafic'):raise ValueError('Usa etiquetas cortas seguidas de valores positivos.')
        if len(rows)>8 or any(len(r)>500 for r in rows):raise ValueError('Usa hasta ocho filas breves.')
        if bars:
            pairs=[(m[1],float(m[2].replace(',','.'))) for m in numbers]
            peak=max(v for _,v in pairs) or 1
        height=220
        sheet=label(70,65,'NIMBO    /    '+mode.upper()+('    ·    BORRADOR IA' if draft else ''),18,'#087976',700)
        for line in textwrap.wrap(title,43):
            sheet+=label(70,height-90,line,39,'#142d52',700)
            height+=50
        height-=97
        for i,row in enumerate(rows):
            if bars:
                name,value=pairs[i]
                sheet+=label(70,height+34,name,21)+rect(444,height,590,44,'#e1eaf2')+rect(444,height,590*value/peak,44,'#087976' if value==peak else '#5160bd')+label(1056,height+32,numbers[i][2],22)
                height+=74
            else:
                lines=textwrap.wrap(row,74)
                sheet+=rect(66,height,1148,len(lines)*35+32,'#ffffff')+label(90,height+40,f'{i+1:02}',21,'#087976',700)
                for line in lines:sheet+=label(160,height+40,line);height+=35
                height+=46
        if draft:
            sheet+=label(70,height+22,'Texto generado en local sin comprobar fuentes. Verifica los datos antes de usarlo.',19,'#83501c')
            height+=45
        height=max(440,height+50)
        sheet=rect(0,0,1280,height,'#f1f6fc',0)+sheet
    else:height=720
    dest=project_path('Nimbo '+kind+' '+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+' '+uuid.uuid4().hex[:5])
    dest.parent.mkdir(exist_ok=True,parents=True)
    report('Renderizando '+kind+'…')
    def svg(t):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="{height}">'+(scene(title,t) if art else sheet)+'</svg>').encode()
    def render(t=0,fmt='png'):
        return subprocess.check_output(['rsvg-convert','-f',fmt],input=svg(t),timeout=10)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        d=Path(tmp)
        (d/'original.svg').write_bytes(svg(0))
        (d/'vista.png').write_bytes(render())
        if not art:
            (d/'documento.pdf').write_bytes(render(0,'pdf'))
            (d/'texto.txt').write_text(title+'\n\n'+'\n'.join(rows))
            if bars:
                with (d/'datos.csv').open('w',newline='') as f:
                    writer=csv.writer(f)
                    writer.writerow(['Etiqueta','Valor'])
                    for name,v in pairs:writer.writerow([("'" if name.lstrip().startswith(('=','+','-','@')) else '')+name,v])
        if movie:
            f=d/'escena.mp4'
            with subprocess.Popen(['ffmpeg','-v','error','-f','image2pipe','-framerate','12','-i','pipe:0','-an','-c:v','libx264','-threads','2','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart',str(f)],stdin=subprocess.PIPE) as proc:
                for i in range(60):proc.stdin.write(render(i/59))
                proc.stdin.close()
                if proc.wait():raise ValueError('Falló la codificación.')
            if int(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=nb_frames','-of','csv=p=0',str(f)]))!=60:raise ValueError('Faltan fotogramas.')
        if any(p.stat().st_size==0 for p in d.iterdir()):raise ValueError('Archivo vacío.')
        d.rename(dest)
    return ('Borrador local para revisar. ' if draft else 'Escena vectorial. ' if art else '')+'Guardado en '+str(dest/('escena.mp4' if movie else 'vista.png' if art else 'documento.pdf'))
