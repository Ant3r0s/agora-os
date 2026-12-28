#!/usr/bin/python
"""Kali bajo demanda, trabajos visibles e informes verificables de Ágora Legacy."""
import argparse,contextlib,datetime,fcntl,html,json,os,re,selectors,shlex,signal,subprocess,sys,time,uuid
from pathlib import Path
HOME=Path.home();WORK=HOME/'Documents/Legacy';REPORTS=HOME/'Documents/Informes/Legacy'
R=Path(os.environ.get('XDG_RUNTIME_DIR',f'/run/user/{os.getuid()}'))
NAME='agora-legacy-kali';IMAGE='agora-legacy:kali';LABEL='org.agora.legacy'
def docker(args,**kw):return subprocess.run(['docker',*args],check=True,text=True,capture_output=True,timeout=kw.pop('timeout',20),**kw).stdout.strip()
def atomic(path,data):
 path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2));tmp.chmod(0o600);tmp.replace(path)
def inspect():
 try:return json.loads(docker(['inspect',NAME]))[0]
 except subprocess.CalledProcessError:return None
def status():
 info=inspect();return {'name':NAME,'image':IMAGE,'exists':bool(info),'running':bool(info and info['State']['Running']),'memory_mib':768,'workspace':str(WORK),'reports':str(REPORTS)}
def ensure():
 WORK.mkdir(parents=True,exist_ok=True);(WORK/'.home').mkdir(exist_ok=True);REPORTS.mkdir(parents=True,exist_ok=True)
 info=inspect()
 if info:
  if info['Config'].get('Labels',{}).get(LABEL)!='1':raise RuntimeError('El nombre del contenedor pertenece a otra instalación.')
  return info
 docker(['create','--name',NAME,'--label',LABEL+'=1','--init','--restart=no','--memory=768m','--memory-swap=1024m','--cpus=1.5','--pids-limit=128','--security-opt=no-new-privileges','--user',f'{os.getuid()}:{os.getgid()}','--env','HOME=/work/.home','--mount',f'type=bind,src={WORK},dst=/work','--add-host','host.docker.internal:host-gateway',IMAGE])
 return inspect()
def start():
 info=ensure()
 if not info['State']['Running']:
  docker(['start',NAME])
  docker(['exec','--user','0',NAME,'sh','-c','getent group \"$2\" >/dev/null || groupadd --gid \"$2\" legacy; getent passwd \"$1\" >/dev/null || useradd --uid \"$1\" --gid \"$2\" -M -s /bin/bash legacy','_',str(os.getuid()),str(os.getgid())])
def stop():
 info=inspect()
 if info and info['State']['Running']:docker(['stop','-t','2',NAME],timeout=10)
def lease_acquire():
 leases=R/'agora-legacy-sesiones';leases.mkdir(exist_ok=True)
 with (R/'agora-legacy-control.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX);ensure()
  for file in leases.glob('*.json'):
   try:
    data=json.loads(file.read_text());os.kill(data['pid'],0)
   except (ProcessLookupError,ValueError,KeyError):file.unlink(missing_ok=True)
  token=leases/(str(os.getpid())+'-'+uuid.uuid4().hex[:8]+'.json');atomic(token,{'pid':os.getpid()})
  if not status()['running']:(R/'agora-legacy-auto').touch()
  start();return token
def lease_release(token):
 with (R/'agora-legacy-control.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX);token.unlink(missing_ok=True)
  for file in token.parent.glob('*.json'):
   try:os.kill(json.loads(file.read_text())['pid'],0)
   except (ProcessLookupError,ValueError,KeyError):file.unlink(missing_ok=True)
  if not any(token.parent.glob('*.json')) and (R/'agora-legacy-auto').exists() and not (R/'agora-legacy-manual').exists():stop();(R/'agora-legacy-auto').unlink(missing_ok=True)
def cancel():
 (R/'agora-legacy-manual').unlink(missing_ok=True)
 for row in jobs():
  if row.get('status')=='ejecutando':(Path(row['folder'])/'cancel.request').touch()
 stop()
def jobs():
 rows=[]
 if not REPORTS.exists():return rows
 for path in sorted(REPORTS.glob('*/job.json'),key=lambda p:p.stat().st_mtime,reverse=True)[:60]:
  try:
   row=json.loads(path.read_text())
   if row.get('status')=='ejecutando' and row.get('owner_pid'):
    try:os.kill(row['owner_pid'],0)
    except ProcessLookupError:row['status']='interrumpido'
   rows.append(row)
  except (OSError,ValueError):pass
 return rows
def redact(argv):
 out=[];hide=False
 for arg in argv:
  if hide:out.append('•••');hide=False;continue
  if arg.lower() in ('--password','--token','--api-key','--secret'):out.append(arg);hide=True
  else:out.append(re.sub(r'(?i)(https?://)[^/@\s]+:[^/@\s]+@',r'\1[credenciales]@',arg))
 return out
def report(row,output):
 folder=Path(row['folder']);ports=[{'port':int(p),'protocol':proto,'state':state,'service':service} for p,proto,state,service in re.findall(r'^(\d+)/(tcp|udp)\s+(open|closed|filtered)\s+(\S+)',output,re.M)]
 row['ports']=ports;row['report_html']=str(folder/'informe.html');row['report_md']=str(folder/'informe.md')
 elapsed=round(row.get('finished',time.time())-row['started'],2);row['seconds']=elapsed
 argv=shlex.join(row['command']);stamp=datetime.datetime.fromtimestamp(row['started']).astimezone().isoformat(timespec='seconds')
 md=f"# {row['title']}\n\n- Estado: {row['status']}\n- Inicio: {stamp}\n- Objetivo: {row.get('target') or 'Herramienta local'}\n- Motor: {IMAGE}\n- Código de salida: {row.get('exit_code')}\n- Duración: {elapsed} s\n- Orden: `{argv}`\n\n## Evidencia\n\n```text\n{output}\n```\n"
 (folder/'informe.md').write_text(md)
 bars=''.join(f'<div class="port"><b>{p["port"]}/{p["protocol"]}</b><span>{html.escape(p["state"])} · {html.escape(p["service"])}</span></div>' for p in ports)
 page='<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>'+html.escape(row['title'])+'</title><style>body{background:#140d10;color:#e7edf3;font:15px system-ui;max-width:1100px;margin:36px auto;padding:20px}h1{color:#ff5a5a}section,.port{border:1px solid #543039;border-radius:12px;padding:18px;margin:14px 0;background:#21151a}.port{display:flex;justify-content:space-between}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:13px monospace}small{color:#a7a1a8}@media print{body{background:white;color:black}section,.port{background:white;color:black;border-color:#aaa}h1{color:#982525}}</style>'
 page+=f'<h1>ÁGORA ▚ LEGACY · {html.escape(row["title"])}</h1><small>{stamp} · {html.escape(row["id"])}</small><section><b>{html.escape(row["status"])}</b> · {elapsed} s · salida {row.get("exit_code")}<p>Objetivo: {html.escape(row.get("target") or "Herramienta local")}</p><pre>{html.escape(argv)}</pre></section>'+bars+'<section><h2>Evidencia de la herramienta</h2><pre>'+html.escape(output)+'</pre></section><small>La salida es evidencia observada. Un puerto abierto no demuestra una vulnerabilidad. Puedes imprimir este informe como PDF.</small></html>'
 (folder/'informe.html').write_text(page)
 try:
  atomic(folder/'job.json',row);pdf=folder/'informe.pdf';subprocess.run([sys.executable,str(Path(__file__).with_name('pdf_report.py')),str(folder/'job.json'),str(folder/'salida.log'),str(pdf)],check=True,timeout=25,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,env={**os.environ,'QT_QPA_PLATFORM':'offscreen'})
  row['report_pdf']=str(pdf)
 except (OSError,subprocess.SubprocessError):row['pdf_note']='PDF no disponible; conserva HTML y Markdown.'
 atomic(folder/'job.json',row)
SELFTEST='''import http.server,threading,subprocess,urllib.request
class Handler(http.server.BaseHTTPRequestHandler):
 def do_GET(self):
  self.send_response(200);self.end_headers();self.wfile.write(b"AGORA_LEGACY_OK")
 def log_message(self,*a):pass
 def handle(self):
  try:super().handle()
  except ConnectionResetError:pass
s=http.server.HTTPServer(("127.0.0.1",0),Handler)
threading.Thread(target=s.serve_forever,daemon=True).start()
p=s.server_port
try:
 print("FASE 1: servidor de prueba propio en 127.0.0.1:"+str(p),flush=True)
 r=subprocess.run(["nmap","--unprivileged","-sT","-Pn","-n","-p",str(p),"127.0.0.1"],capture_output=True,text=True)
 print(r.stdout+r.stderr,flush=True)
 assert r.returncode==0 and "/tcp open" in r.stdout,r.stdout+r.stderr
 print("FASE 2: HTTP "+urllib.request.urlopen("http://127.0.0.1:"+str(p),timeout=4).read().decode(),flush=True)
 print("RESULTADO: TCP y HTTP comprobados contra el laboratorio propio.",flush=True)
finally:s.shutdown();s.server_close()
'''
def run(argv,title='Operación Kali',target='',job_id=None,timeout=600,root=False):
 if not argv or len(argv)>100 or any('\0' in a or len(a)>16000 for a in argv):raise ValueError('Usa una orden válida como lista de argumentos.')
 job_id=job_id or uuid.uuid4().hex[:16]
 if not re.fullmatch('[a-f0-9]{16}',job_id):raise ValueError('Identificador no válido')
 os.umask(0o077);WORK.mkdir(parents=True,exist_ok=True);REPORTS.mkdir(parents=True,exist_ok=True);lock=open(R/'agora-legacy-operacion.lock','a')
 try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 except BlockingIOError:lock.close();raise RuntimeError('Ya hay una operación Kali activa. Puedes seguirla o detenerla en Legacy.')
 folder=REPORTS/(datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+job_id);folder.mkdir();row={'id':job_id,'title':title[:160],'target':target[:500],'started':time.time(),'status':'ejecutando','folder':str(folder),'command':redact(argv),'container':NAME,'exit_code':None,'owner_pid':os.getpid()};atomic(folder/'job.json',row)
 lease=lease_acquire();process=None;output=bytearray();cancelled=False
 def interrupt(*_):
  nonlocal cancelled
  cancelled=True
  with contextlib.suppress(Exception):stop()
 old={sig:signal.signal(sig,interrupt) for sig in (signal.SIGTERM,signal.SIGINT)}
 try:
  start();print('LEGACY · '+job_id+' · '+shlex.join(redact(argv)),flush=True)
  process=subprocess.Popen(['docker','exec','--user','0' if root else f'{os.getuid()}:{os.getgid()}',NAME,*argv],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,bufsize=0)
  selector=selectors.DefaultSelector();selector.register(process.stdout,selectors.EVENT_READ);deadline=time.monotonic()+timeout
  with (folder/'salida.log').open('wb') as log:
   while True:
    if cancelled or time.monotonic()>deadline:
     row['status']='cancelado' if cancelled else 'tiempo agotado';stop();break
    if not selector.select(.2):
     if process.poll() is not None:break
     continue
    chunk=os.read(process.stdout.fileno(),16384)
    if not chunk:break
    output.extend(chunk);log.write(chunk);log.flush();sys.stdout.buffer.write(chunk);sys.stdout.buffer.flush()
    if len(output)>8_000_000:row['status']='salida demasiado grande';stop();break
  selector.close();process.stdout.close();code=process.wait(timeout=8);row['exit_code']=code
  if (folder/'cancel.request').exists():row['status']='cancelado'
  elif row['status']=='ejecutando':row['status']='terminado' if code==0 else 'error'
 except Exception as error:row['status']='error';output.extend(('\nERROR: '+str(error)).encode());print('LEGACY · ERROR: '+str(error),flush=True)
 finally:
  if process and process.poll() is None:
   with contextlib.suppress(Exception):stop();process.wait(timeout=8)
  with contextlib.suppress(Exception):lease_release(lease)
  row['finished']=time.time();report(row,output.decode(errors='replace'));lock.close()
  for sig,handler in old.items():signal.signal(sig,handler)
 print('\nINFORME · '+row['report_html'],flush=True)
 try:
  sys.path.insert(0,str(HOME/'.local/share/taller'));import nimbo_campana as camp
  if camp.activa():camp.anotar(camp.activa(),'escaneo',title,'Estado: '+row['status']+' · Informe: '+row['report_html'],shlex.join(row['command']),{'objetivo':target,'puertos':[str(p['port'])+'/'+p['protocol'] for p in row['ports']]})
 except (OSError,ValueError,ImportError):pass
 return row
def shell(root=False):
 lease=lease_acquire()
 def interrupt(signum,frame):raise SystemExit(128+signum)
 previous={sig:signal.signal(sig,interrupt) for sig in (signal.SIGHUP,signal.SIGTERM,signal.SIGINT)}
 try:return subprocess.call(['docker','exec','-it','--user','0' if root else f'{os.getuid()}:{os.getgid()}',NAME,'/bin/bash'])
 finally:
  lease_release(lease)
  for sig,handler in previous.items():signal.signal(sig,handler)
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['status','start','stop','shell','run','selftest','install']);p.add_argument('--root',action='store_true');p.add_argument('--title',default='Operación Kali');p.add_argument('--target',default='');p.add_argument('--id');p.add_argument('--timeout',type=int,default=600);raw=sys.argv[1:];argv=[]
 if '--' in raw:
  index=raw.index('--');argv=raw[index+1:];raw=raw[:index]
 a=p.parse_args(raw)
 if a.action=='status':print(json.dumps(status(),ensure_ascii=False));return
 if a.action=='start':
  lease=lease_acquire();(R/'agora-legacy-manual').touch();lease_release(lease);print('Kali iniciado.');return
 if a.action=='stop':cancel();print('Kali detenido.');return
 if a.action=='shell':raise SystemExit(shell(a.root))
 if a.action=='install':
  if not argv or not all(re.fullmatch('[a-z0-9][a-z0-9+.-]{0,80}',v) for v in argv):raise ValueError('Indica nombres de paquetes apt válidos.')
  argv=['bash','-lc','apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends '+shlex.join(argv)+'; result=$?; for binary in /usr/bin/nmap /usr/lib/nmap/nmap; do if [ -f \"$binary\" ]; then setcap -r \"$binary\" 2>/dev/null || true; fi; done; exit \"$result\"'];a.root=True;a.title='Instalar paquetes Kali'
 elif a.action=='selftest':
  a.id=a.id or uuid.uuid4().hex[:16];test=WORK/'.legacy'/('selftest-'+a.id+'.py');test.parent.mkdir(parents=True,exist_ok=True);test.write_text(SELFTEST);argv=['python3','-u','/work/.legacy/'+test.name];a.title='Prueba real TCP y HTTP';a.target='127.0.0.1 dentro de Kali'
 row=run(argv,a.title,a.target,a.id,max(5,min(a.timeout,86400)),a.root);raise SystemExit(0 if row['status']=='terminado' else 1)
if __name__=='__main__':
 try:main()
 except Exception as error:print('Legacy: '+str(error),file=sys.stderr);raise SystemExit(1)
