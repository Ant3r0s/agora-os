"""Borradores locales. La generación no conoce credenciales ni publica."""
from pathlib import Path
import json,re,sys,subprocess,tempfile,datetime,uuid,urllib.request
from forja import project_path
def parse(text):
    text=re.sub(r'^(?:oye[, ]+)?(?:nimbo[, ]+)?','',text.strip(),flags=re.I)
    if not re.match(r'^(?:sube|publica|prepara|escribe|crea|genera|haz|redacta|diseña)(?:me)?\b',text,re.I):return
    networks=set('LinkedIn' if m.lower().startswith('link') else 'Instagram' for m in re.findall(r'\b(?:linked\s?in|insta(?:gram)?)\b',text,re.I))
    if not networks or not re.search(r'\b(?:post|publicaci[oó]n|copy|contenido|carrusel|publica|sube)\b',text,re.I):return
    if len(networks)>1:raise ValueError('Prepara una red cada vez para revisar cada audiencia.')
    if re.search(r'\b(carrusel|reel|video|vídeo|historia)\b',text,re.I):raise ValueError('Por ahora puedo preparar un post con una imagen.')
    if len(text)>800:raise ValueError('Resume el encargo en 800 caracteres.')
    return networks.pop(),text
def compose(network,brief):
    from assistant import Signals,Engine,preferred_model
    e=Engine(Signals())
    try:
        e.load_model(preferred_model())
        schema={'type':'object','properties':{'titulo':{'type':'string','maxLength':48},'copy':{'type':'string'},'tags':{'type':'array','items':{'type':'string'},'minItems':3,'maxItems':5}},'required':['titulo','copy','tags'],'additionalProperties':False}
        system=f'Redacta en español para {network}. Título breve de 3 a 6 palabras para la portada. Copy de 50 a 95 palabras con una apertura concreta, un consejo útil y una pregunta final. Escribe con naturalidad. No inventes cifras, testimonios, enlaces, experiencias ni nombres. Sin Markdown. De 3 a 5 hashtags relevantes de una palabra en tags. Solo un borrador.'
        req=e.request(dict(messages=[dict(role='system',content=system),dict(role='user',content=brief)],max_tokens=490,temperature=.48,response_format={'type':'json_schema','json_schema':{'name':'post','schema':schema}}))
        with urllib.request.urlopen(req,timeout=155) as r:
            draft=json.loads(json.load(r)['choices'][0]['message']['content'])
        title=' '.join(draft['titulo'].split())
        copy=draft['copy'].strip()
        tags=list(dict.fromkeys('#'+re.sub(r'[^\w]','',tag) for tag in draft['tags']))
        if not title or len(title)>90 or len(copy)<20 or not all(2<=len(t)<=50 for t in tags):raise ValueError('Borrador incompleto. Prueba con un tema más concreto.')
        return title,copy+'\n\n'+' '.join(tags)
    finally:e.terminate(e.server)

def cover(title,network):
    from PIL import Image,ImageDraw,ImageFont
    import io,random
    rng=random.Random(title)
    im=Image.new('RGB',(1080,1080),'#0c1935')
    d=ImageDraw.Draw(im)
    def font(n):return ImageFont.truetype('/usr/share/fonts/noto/NotoSans-Bold.ttf',n)
    accent,base=('#66edcf','#3258dc') if network=='LinkedIn' else ('#ffbf90','#a53ccc')
    for j in range(1080):
        d.line((0,j,1080,j),fill=(14+j//83,23+j//52,54+j//32))
    for j in range(9):
        x=690+j*49;y=150+j*23
        d.ellipse((x-250,y-250,x+250,y+250),outline=base,width=5)
    d.rounded_rectangle((70,83,187,96),7,fill=accent)
    for size in range(102,42,-3):
        f=font(size);lines=['']
        for word in title.split():
            wanted=(lines[-1]+' '+word).strip()
            if d.textlength(wanted,font=f)>915 and lines[-1]:lines.append(word)
            else:lines[-1]=wanted
        if len(lines)*size<420 and all(d.textlength(s,font=f)<=915 for s in lines):break
    else:raise ValueError('Acorta el título de la portada.')
    for j,s in enumerate(lines):
        d.text((70,630-(len(lines)-j)*int(size*1.22)),s,font=f,fill='white' if j<len(lines)-1 else accent)
    for j in range(13):
        x=75+j*74;y=rng.randint(720,948)
        d.rounded_rectangle((x,y,x+47,1000),23,fill=base if j%4 else accent)
    buf=io.BytesIO();im.save(buf,'JPEG',quality=93);return buf.getvalue()

def show(path):
    subprocess.Popen([sys.executable,str(Path(__file__).with_name('revision.py')),str(path)],start_new_session=True)
def create(request,progress,open_view=True):
    network,brief=request
    progress('Redactando en local para '+network)
    title,copy=compose(network,brief)
    progress('Creando la portada y verificando los archivos')
    jpg=cover(title,network)
    dest=project_path('Nimbo '+network+' '+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+' '+uuid.uuid4().hex[:5])
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        d=Path(tmp)
        (d/'copy.txt').write_text(copy)
        (d/'titulo.txt').write_text(title)
        (d/'portada.jpg').write_bytes(jpg)
        (d/'red.txt').write_text(network)
        if (d/'copy.txt').read_text()!=copy or not jpg.startswith(b'\xff\xd8'):raise ValueError('No se guardó bien la entrega.')
        d.rename(dest)
    if open_view:show(dest)
    return 'Borrador para revisar. Sin publicar. '+str(dest)
