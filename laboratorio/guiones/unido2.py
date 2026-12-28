src=open('/tmp/caja/correo7.py').read();exec(src[:src.index("sh=C.Programa(app)")+len("sh=C.Programa(app)")])
import json,lazos,contactos_motor as G,vida_ia,ia_local
from unittest import mock
KEYS['yo@localhost.test']='x';M.save_accounts([{'correo':'yo@localhost.test','nombre':'D','imap':'localhost','imap_puerto':1143,'smtp':'localhost','smtp_puerto':1025,'sin_cifrar':True}])
sh=C.Programa(app);print('cuentas',len(sh.accounts))
G.save({'nombre':'Ana Ruiz','correos':['ana@ejemplo.es'],'telefonos':[],'empresa':'','notas':'','nacio':''})
doc=H/'Documentos';doc.mkdir(exist_ok=True);(doc/'plan.txt').write_text('plan')
lazos.orden=lambda p,w:(print('ORDEN',p,flush=True),sh.order(json.dumps(w)))
os.environ['ÁGORA_CONV']='c1';import nimbo_mcp_servidor as S
if 'nimbo_vida' not in S.TOOLS:print('SIN HERRAMIENTA',[k for k in S.TOOLS])
S.person=lambda *a:print('PREGUNTA',a[0],flush=True)
def call(**a):r=S.handle({'method':'tools/call','params':{'name':'nimbo_vida','arguments':a}});print(a,'=>',r['content'][0]['text'][:260] if r.get('content') else r,flush=True);QTest.qWait(500)
call(op='quien',texto='ana');call(op='correo',para='Ana',asunto='La cena',texto='Llego sobre las diez.',adjuntos=[str(doc/'plan.txt')])
w=sh.windows[-1];print(type(w).__name__,[x.text()[:60] for x in w.findChildren(C.QLineEdit)],flush=True);w.grab().save('/tmp/fotos/carta-Virtual-0.png')
call(op='correo',para='Zutano',texto='x');call(op='buscar',texto='plan',donde=['archivo']);call(op='musica',accion='que')
print('errores',len(bad),flush=True);os._exit(0)
