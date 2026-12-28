"""Monta las capturas de «Descubre Ágora» con lo que han dejado las pruebas (datos inventados). Se ejecuta fuera de la caja, sin pantalla.
Antes: puente1 (p1), isla3 (i1), contigo2 (c4), vida1 (v1), vida5 (h1), vida3 (m1), vida4 (v4), editor1 (e1), arch2 (ar), nav (n), term1 (h), monitor1 (mo), mesas (r3)."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFilter,ImageFont
C=Path.home()/'.cache/agora-laboratorio';OUT=Path.home()/'.local/share/nimbo-centro-vitral/assets/descubre';OUT.mkdir(parents=True,exist_ok=True)
def img(n):return Image.open(C/f'fotos-{n}.png').convert('RGB')
CITY=img('p1/1-ciudad-Virtual-0')
def desk(*wins,base=CITY,dim=0):
    im=base.copy()
    if dim:im=Image.blend(im,Image.new('RGB',im.size,'#0c2836'),dim)
    for n,box in wins:
        a=n if isinstance(n,Image.Image) else img(n);x,y,w=box;h=round(a.height*w/a.width);a=a.resize((w,h),Image.LANCZOS)
        m=Image.new('L',(w,h),0);ImageDraw.Draw(m).rounded_rectangle((0,0,w-1,h-1),14,fill=255)
        s=Image.new('L',im.size,0);ImageDraw.Draw(s).rounded_rectangle((x-2,y+8,x+w+2,y+h+14),18,fill=150);im.paste(Image.new('RGB',im.size,'#031018'),(0,0),s.filter(ImageFilter.GaussianBlur(16)))
        im.paste(a,(x,y),m);ImageDraw.Draw(im).rounded_rectangle((x,y,x+w-1,y+h-1),14,outline='#8fc6d2',width=1)
    return im
def panel(n,box):return img(n).crop(box)
def hands():
    rows=[('✋','Pausa o sigue'),('✊','Silencio'),('👍','Más volumen'),('👎','Menos volumen'),('👈','Atrás'),('👉','Adelante'),('✌','Ágora'),('🤏','Coger y llevar')]
    im=Image.new('RGB',(920,440),'#123646');d=ImageDraw.Draw(im);e=ImageFont.truetype('/usr/share/fonts/noto/NotoColorEmoji.ttf',109)
    import subprocess
    f=ImageFont.truetype(subprocess.check_output(['fc-match','-f','%{file}','Adwaita Sans'],text=True),23)
    for k,(g,t) in enumerate(rows):
        x,y=k%4*225+18,k//2//2*210+14
        d.rounded_rectangle((x,y,x+209,y+196),18,fill='#1a4a5c',outline='#5fb4c4');s=Image.new('RGBA',(150,136),(0,0,0,0));ImageDraw.Draw(s).text((7,4),g,font=e,embedded_color=True);s=s.resize((112,102),Image.LANCZOS);im.paste(s,(x+50,y+26),s);d.text((x+104,y+160),t,font=f,fill='#eef8fa',anchor='mm')
    return im
A=panel('i1/buscar',(383,0,985,390));Z=panel('i1/desplegado',(383,0,985,530))
t=img('h/1-fallo');T=Image.new('RGB',(1100,520));T.paste(t.crop((0,0,1100,348)),(0,0));T.paste(t.crop((0,448,1100,620)),(0,348))
S={'primeros':CITY,'lupa':desk((Z,(383,44,602))),'ventanas':desk(('ar/archivos',(18,60,665)),('e1/1-codigo',(690,60,658)),dim=.25),'ia':img('c4/ideas'),'ciudad':img('p1/3-lamina-Virtual-0'),
   'vida':desk(('v1/unida',(40,58,800)),('h1/2-lleno',(700,130,630)),dim=.25),'musica':desk(('v4/mural',(40,58,880)),('m1/m_e1',(950,64,376)),dim=.25),'archivos':desk(('ar/archivos',(170,54,980)),dim=.25),
   'navegador':desk(('n/1-portada',(40,60,860)),(T,(610,330,720)),dim=.25),'manos':desk((hands(),(223,120,920)),dim=.35),'cuidar':desk(('mo/m1',(233,56,900)),dim=.25)}
for k,im in S.items():
    im=im.resize((1100,round(im.height*1100/im.width)),Image.LANCZOS);im.save(OUT/f'{k}.webp',quality=82,method=5)
print({p.name:p.stat().st_size//1024 for p in OUT.iterdir()})
W=[Image.open(OUT/f'{k}.webp').resize((550,309)) for k in S];o=Image.new('RGB',(1650,1236))
for k,a in enumerate(W):o.paste(a,(k%3*550,k//3*309))
o.save(C/'hoja.png')
