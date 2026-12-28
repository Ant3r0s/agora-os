import sys,os,time,json,subprocess
from pathlib import Path
from datetime import datetime,timedelta
H=Path.home();B=H/'.local/share/nimbo-centro';sys.path[:0]=[str(B),str(H/'.local/share/taller')]
for d in('.local/share/nimbo-agenda','.local/share/nimbo-notas','.local/share/nimbo-contactos','Documents/Notas','.local/share/nimbo-lazos'):subprocess.run(['rm','-rf',str(H/d)])
import lazos,vida_ia as V,ia_local as I,contactos_motor as C
print('lazos en',lazos.FILE);lazos.FILE.unlink(missing_ok=True)
ran=[];lazos._run=lambda a:ran.append(a[-1])
os.environ['ÁGORA_CONV']='c1';os.environ['ÁGORA_SLOT']='codex'
import nimbo_mcp_servidor as S
print('herramienta','nimbo_vida' in S.TOOLS, 'conv',bool(S.CONV))
asked=[];S.person=lambda q,d='':asked.append(q)
import nimbo_agente;[p.unlink() for p in nimbo_agente.LIVE.glob('vida-*')]
C.save({'nombre':'Ana Prueba','correos':['ana@x.es'],'telefonos':[]})
def call(**a):
    r=S.handle({'method':'tools/call','params':{'name':'nimbo_vida','arguments':a}});print(a['op'],'✗' if r.get('isError') else '✓',r['content'][0]['text'][:300].replace('\n',' / '));return r['content'][0]['text']
c=call(op='cita',texto='cena con Ana el viernes a las 21',notas='llevar vino');n=call(op='nota',titulo='Regalos',texto='- [ ] libro para Ana, tarjeta 4111 1111 1111 1111')
call(op='cita',texto='cena algún día');print('sin preguntar aún',asked)
call(op='agenda',dias=14);s=call(op='buscar',texto='ana');call(op='hoy');print('pregunta',len(asked))
call(op='unir',ref=c.split('Referencia: ')[1],con=n.split('Referencia: ')[1]);p=C.everyone('ana')[0];call(op='unir',ref='persona '+p['id'],con=c.split('Referencia: ')[1]);call(op='unir',ref='persona nadie',con='nota x')
print('puentes',lazos.puentes(),[(r['at1'],r['bt'],r['quien']) for r in lazos.ultimos()])
call(op='musica',texto='Satie');print(ran[-1]);call(op='nota',ref=n.split('nota ')[-1],texto='- [ ] flores');call(op='borrar')
class T:
    text='';said='';conv={'id':'x'};delta=lambda s,t:setattr(s,'said',s.said+t)
    class board:step=staticmethod(lambda *a:None)
    class stopped:is_set=staticmethod(lambda:False)
for q in ['Ponme una cita con el dentista el jueves a las 10','ponme una cita con el dentista','busca en mis notas libro','¿qué me espera hoy?','pon música de Satie']:
    t=T();t.text=q;a,d=I.choose(q);I.Hacer(t,{'agenda':lambda:[]}).run(a,d);print(q,'→',a,'→',t.said[:200].replace('\n',' / '))
t=T();t.text='¿qué tengo esta semana?';I.Hacer(t,{'agenda':lambda:[{'start':(datetime.now()+timedelta(days=1)).isoformat()[:16],'title':'De Google'}]}).agenda('');print(t.said)
print(ran[-1],'modelo encendido',I.motor.on());os._exit(0)
