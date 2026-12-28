import os
src=open('/tmp/caja/cpu1.py').read().split('a=t()')[0];exec(src)
def see(n):
    a=t();time.sleep(4);b=t();print(n,{k:round((b[k]-a.get(k,0))/4,1) for k in b if b[k]-a.get(k,0)>1},flush=True)
subprocess.run(['busctl','--user','call','org.kde.plasmashell','/org/kde/osdService','org.kde.osdService','volumeChanged','ii','60','100']);see('con volumen');see('después');see('después 2')
a=subprocess.Popen(['wl-copy','--foreground','hola'],stdin=subprocess.DEVNULL);see('copiado');a.terminate();see('cerrado');see('cerrado 2')
subprocess.run(['spectacle','-b','-n','-f','-o','/tmp/fotos/x.png']);see('captura');see('captura 2');see('captura 3')
print(open('/tmp/fotos/isla.log').read()[-600:])
