"""Forasteros y sueños, con sesiones inventadas: globos, mano levantada, ayudantes, láminas, luna, Tu día y Descubre."""
src=open('/tmp/caja/hueco1.py').read().split('def va(h):')[0];exec(src)
from datetime import datetime,timezone
def iso(b=0):return datetime.fromtimestamp(time.time()-b,timezone.utc).isoformat().replace('+00:00','Z')
C=Path.home()/'.claude/projects/-w-tienda';C.mkdir(parents=True,exist_ok=True)
def put(name,door,cwd,*rows,sub=''):
    p=C/(f'{name}/subagents/agent-{sub}.jsonl' if sub else name+'.jsonl');p.parent.mkdir(parents=True,exist_ok=True)
    with open(p,'a') as f:
        for r in rows:f.write(json.dumps({'entrypoint':door,'cwd':cwd,'timestamp':iso(r.pop('b',0)),**r},separators=(',',':'))+'\n')
def me(b=0):return {'type':'user','message':{'content':'hola'},'b':b}
def use(n,i='t1',b=0):return {'type':'assistant','message':{'stop_reason':'tool_use','content':[{'type':'tool_use','id':i,'name':n}]},'b':b}
def end():return {'type':'assistant','message':{'stop_reason':'end_turn','content':[{'type':'text','text':'ya'}]}}
import nimbo_memoria as m
def va(h):
    w=h.windows[0];S=w.output_name;Q=os.environ.get('Q','x')
    put('aaa','claude-desktop','/w/tienda-online',me(200),use('Agent'))
    put('aaa','cli','/w/tienda-online',me(100),use('Grep'),sub='k1');put('aaa','cli','/w/tienda-online',me(100),use('WebFetch'),sub='k2')
    put('bbb','cli','/w/facturas',me(90),use('AskUserQuestion'))
    x=Path.home()/f'.codex/sessions/{datetime.now():%Y/%m/%d}';x.mkdir(parents=True,exist_ok=True)
    (x/'rollout-2026-12-28T10-00-00-01a2b263-d4d8-7a82-a6b9-583b7c48e145.jsonl').write_text('\n'.join(json.dumps(r) for r in (
      {'type':'session_meta','payload':{'cwd':'/w/web-del-restaurante','originator':'Codex Desktop','source':'vscode'}},{'type':'event_msg','timestamp':iso(300),'payload':{'type':'task_started'}},{'type':'response_item','timestamp':iso(2),'payload':{'type':'custom_tool_call','name':'apply_patch','call_id':'c'}}))+'\n')
    for t in ('Trabajo en Madrid','Trabajo en Valencia','Las facturas van a la carpeta Gastos','Las facturas van a la carpeta Gastos del Escritorio'):m.add(t)
    d=m.rows();d.append({'id':'viejo','text':'El curso acaba el 12 de noviembre','at':time.time()-60*86400});m.files._atomic(m.PATH,d)
    w.set_city(True);T(9000);h.sleep_on_it();T(2500);h.visitors();T(5000)
    print('fuera',[(r['proyecto'],r['estado'],r['sitio'],len(r['equipo'])) for r in h.outsiders],'sueños',[r['clase'] for r in h.dreams],flush=True)
    L=w.pages['workspace'].port;print('globos',{k[:5]:(round(g['at'].x()),round(g['at'].y())) for k,g in L.life.sky.guests.items()},'luna',L.life.sky.moon)
    bg(lambda:foto.shot('1-ciudad',S))
    t=time.perf_counter()
    for _ in range(20):L.grab()
    a=(time.perf_counter()-t)/20;g=L.life.sky.guests;L.life.sky.guests={};mo=L.life.sky.moon;L.life.sky.moon=0;t=time.perf_counter()
    for _ in range(20):L.grab()
    print('por cuadro %.1f ms con, %.1f sin'%(a*1000,(time.perf_counter()-t)/20*1000));L.life.sky.guests=g;L.life.sky.moon=mo
    def world(c):
        q=w.glass.to_screen(c);return w.mapToGlobal(q.toPoint())
    R=Raton();sky=L.life.sky
    c=world(sky.where(sky.guests['bbb']));R.go(c.x(),c.y(),T);T(500);print('encima',sky.focus,repr(L.toolTip()));R.click();T(1500);print('lámina',[k.key for k in w.compas]);bg(lambda:foto.shot('2-forasteros',S))
    w.open_compa('suenos');T(1500);bg(lambda:foto.shot('3-suenos',S))
    if Q=='x':
        lam=w.compas[-1];from PyQt6.QtWidgets import QPushButton
        [b for b in lam.findChildren(QPushButton) if b.accessibleName().startswith('Quedarme con: Trabajo en Valencia')][0].click();T(600);print([r['text'] for r in m.rows()],len(h.dreams));bg(lambda:foto.shot('4-hecho',S))
    w.close_compa('suenos');w.page('control');T(1500);bg(lambda:foto.shot('5-tudia',S))
    import descubre;descubre.show(w,'nuevo');T(1500);bg(lambda:foto.shot('6-descubre',S))
    T(700);w.close_compa('forasteros');    put('bbb','cli','/w/facturas',end());w.page('workspace');w.set_city(True);T(5500);print('se va',{k:round(g['gone'],2) for k,g in sky.guests.items()},[r['estado'] for r in h.outsiders]);bg(lambda:foto.shot('7-adios',S))
    return 100
base.go([('',va)])
