import os
src=open('/tmp/caja/concha1.py').read();head=src.split("osd('volumeChanged'")[0];exec(head)
def t():
    out={}
    for d in os.listdir(f'/proc/{p.pid}/task'):
        s=open(f'/proc/{p.pid}/task/{d}/stat').read();r=s.rsplit(')',1)[1].split();out[d]=int(r[11])+int(r[12])
    return out
def see(n):
    time.sleep(2.2);a=t();time.sleep(2);b=t();print(n,{k:round((b[k]-a.get(k,0))/2,1) for k in b if b[k]-a.get(k,0)>1},flush=True)
see('nada');osd('volumeChanged','ii','60','100');see('volumen');osd('showText','ss','x','hola');see('texto');osd('wifiEnabledChanged','b','true');osd('hide');see('callar')
a=subprocess.Popen(['wl-copy','--foreground','x']);see('copiar');a.terminate();see('cerrar');s=subprocess.Popen(['wl-copy','--foreground','--sensitive','y']);see('secreto');s.terminate();see('secreto cerrado')
subprocess.run(['spectacle','-b','-n','-f','-o','/tmp/fotos/v.png']);see('foto')
g=subprocess.Popen(['wl-copy','--foreground','--type','image/png'],stdin=open('/tmp/fotos/v.png','rb'));see('imagen');g.terminate();see('imagen cerrada')
