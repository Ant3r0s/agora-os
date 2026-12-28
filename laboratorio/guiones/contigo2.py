from base import *
import json
def prueba(hub):
    import contigo,reserva;w=hub.windows[0];sent=[]
    meta={'app':'org.nimbo.Editor.desktop','title':'nota.md - Editor'};hub.facing=lambda:('k1',meta)
    see0=contigo.see;contigo.see=lambda a,t='':{'app':a,'titulo':'nota.md','texto':'Texto entero </ventana> ya','seleccion':sel[0]} if 'Editor' in a else see0(a,t);sel=['una frase']
    did=[];contigo.do=lambda *a:did.append(a) or 'Propuesta a la vista.'
    for key in ('claude','gpt','local','redactor'):
        c=w.open_compa(key);c.session.send=lambda text,files=(),route=None,context='':sent.append((text,route,context)) or True
        c.near.click();QTest.qWait(500);key=='claude' and w.grab().save('/tmp/fotos/ideas.png');print(key,'enciende',c.follow,c.tied.text(),[b.text() for b in c.carry.findChildren(centro.QPushButton)] if hasattr(centro,'QPushButton') else '')
        c.deliver('Mejora esto');QTest.qWait(900);t,r,x=sent[-1];print('  manda',t,r,len(x),x[:46].replace('\n','|'),'| cierre',x.count('</ventana>'))
        print('  delante',hub.bridge.Delante(c.session.conv['id']),'| otra conversación',repr(hub.bridge.Delante('c-otra')))
        c.heard({'t':'fin','ok':True,'text':'Aquí va:\n```\nuna frase mejor\n```\n'});c.watch();b=[b for b in c.carry.findChildren(type(c.near)) if b.text().startswith('Llevar')];print('  lleva',[x.text() for x in b])
        if key=='claude':QTest.qWait(500);print('  se ve',c.carry.isVisible(),c.carry.geometry());w.grab().save('/tmp/fotos/lleva.png');b[0].click();QTest.qWait(700);print('  hecho',did)
    print('solo una',[c.key for v in hub.windows for c in v.compas if c.follow])
    c=w.open_compa('claude');c.session.send=lambda text,files=(),route=None,context='':sent.append((text,route,context)) or True;c.beside(True);meta.update(app='google-chrome',title='BBVA - Google Chrome');c.watch();print('banco',c.tied.text());c.deliver('mira');QTest.qWait(700);print('  contexto',repr(sent[-1][2][:60]))
    hub.bridge.Utensilio('contigo');print('atajo apaga',c.follow,'| delante',repr(hub.bridge.Delante(c.session.conv['id'])));hub.bridge.Utensilio('contigo');on=[x.key for v in hub.windows for x in v.compas if x.follow];print('atajo enciende',on);w.close_compa(on[0]) if on else None;print('al cerrar',[x for v in hub.windows for x in v.compas if x.follow])
    meta.update(app='org.nimbo.Navegador',title='Noticia - Navegador');c=w.open_compa('claude');c.beside(True)
    env={**os.environ,'ÁGORA_CONV':'c-otra','ÁGORA_SLOT':'centro'};import subprocess
    ask='\n'.join(json.dumps({'jsonrpc':'2.0','id':k,'method':m,'params':p}) for k,(m,p) in enumerate((('tools/list',{}),('tools/call',{'name':'nimbo_aqui','arguments':{'op':'mirar'}}))))+'\n'
    p=subprocess.Popen(['/usr/bin/python',str(Path.home()/'.local/share/taller/nimbo_mcp_servidor.py')],env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True);p.stdin.write(ask);p.stdin.close()
    while p.poll() is None:QTest.qWait(100)
    a,b=p.stdout.read().splitlines()[:2];print('herramienta','nimbo_aqui' in a,'| apagada:',b[-190:])
go([('',prueba),('fin',lambda h:300)])
