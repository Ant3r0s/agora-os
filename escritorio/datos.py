"""Lecturas de estado del PC y proveedores, sin datos simulados."""
import json,os,subprocess,time,socket,datetime,shutil
from pathlib import Path
import psutil,requests
ROOT=Path.home()/'.local/share/taller'
R=Path(os.environ['XDG_RUNTIME_DIR'])
def command(args,timeout=3):
 try:return subprocess.check_output(args,stderr=subprocess.DEVNULL,text=True,timeout=timeout,env={**os.environ,'LC_ALL':'C.UTF-8','LANG':'C.UTF-8'}).strip()
 except Exception:return ''
def local():
 mem=psutil.virtual_memory();disk=psutil.disk_usage(str(Path.home()));battery=psutil.sensors_battery();net=psutil.net_io_counters()
 state={}
 try:state=json.loads((R/'taller-agentes-status.json').read_text())
 except Exception:pass
 temps=[]
 try:temps=[t.current for ts in psutil.sensors_temperatures().values() for t in ts if t.current>0]
 except Exception:pass
 return dict(cpu=psutil.cpu_percent(),mem=mem.percent,available=mem.available/1024**3,used=mem.used/1024**3,disk=disk.percent,free=disk.free/1024**3,battery=battery.percent if battery else None,plug=battery.power_plugged if battery else None,up=time.time()-psutil.boot_time(),rx=net.bytes_recv,tx=net.bytes_sent,temp=max(temps) if temps else None,agents=state)
def network():
 device=command(['nmcli','-t','-f','DEVICE,TYPE,STATE','device']).splitlines()
 wifi=next((x for x in device if ':wifi:connected' in x),None)
 active=command(['nmcli','-t','-f','ACTIVE,SSID,SIGNAL','dev','wifi','list','--rescan','no']).splitlines()
 current=next((l for l in active if l.startswith('yes:')),None)
 if current:
  parts=current.rsplit(':',1);ssid=parts[0][4:];strength=int(parts[-1]) if parts[-1].isdigit() else None
 else:ssid='Sin conexión Wi-Fi';strength=None
 route=command(['ip','-j','route','show','default'])
 try:gateway=json.loads(route)[0]['gateway']
 except Exception:gateway=None
 def ping(target):
  if not target:return None
  result=command(['ping','-n','-c','1','-W','1',target],2)
  import re
  match=re.search(r'time[=<]([0-9.]+)',result)
  return float(match[1]) if match else None
 return dict(ssid=ssid,strength=strength,gateway=gateway,lan=ping(gateway),wan=ping('1.1.1.1'),interface=wifi.split(':')[0] if wifi else '',address=command(['hostname','-I']).split()[:2])
def city():
 """La primera de tus ciudades en El Tiempo."""
 from cielo_motor import places
 return places()[0]
def weather():
 here=city()
 url='https://api.open-meteo.com/v1/forecast'
 r=requests.get(url,params={'latitude':here['lat'],'longitude':here['lon'],'current':'temperature_2m,relative_humidity_2m,apparent_temperature,is_day,precipitation,weather_code,wind_speed_10m','daily':'temperature_2m_max,temperature_2m_min,sunrise,sunset','timezone':'auto','timeformat':'unixtime','forecast_days':1},timeout=10);r.raise_for_status();d=r.json();c=d['current']
 codes={0:'Despejado',1:'Casi despejado',2:'Nubes y claros',3:'Cubierto',45:'Niebla',48:'Niebla',51:'Llovizna',53:'Llovizna',55:'Llovizna',56:'Llovizna helada',57:'Llovizna helada',66:'Lluvia helada',67:'Lluvia helada',77:'Nieve',82:'Chubascos fuertes',85:'Nevada',86:'Nevada',96:'Tormenta con granizo',99:'Tormenta con granizo',61:'Lluvia',63:'Lluvia',65:'Lluvia intensa',71:'Nieve',73:'Nieve',75:'Nieve',80:'Chubascos',81:'Chubascos',95:'Tormenta'}
 return dict(city=here['nombre'],temp=c['temperature_2m'],feel=c['apparent_temperature'],humidity=c['relative_humidity_2m'],wind=c['wind_speed_10m'],label=codes.get(c['weather_code'],'Consultar previsión'),hi=d['daily']['temperature_2m_max'][0],lo=d['daily']['temperature_2m_min'][0],code=c['weather_code'],is_day=c['is_day'],sunrise=d['daily']['sunrise'][0],sunset=d['daily']['sunset'][0],at=time.time())
def hourly(most=12):
 here=city()
 url='https://api.open-meteo.com/v1/forecast'
 r=requests.get(url,params={'latitude':here['lat'],'longitude':here['lon'],'hourly':'temperature_2m,precipitation_probability,weather_code','timezone':'auto','forecast_days':2,'timeformat':'unixtime'},timeout=10);r.raise_for_status();h=r.json()['hourly']
 now=time.time();out=[]
 for i,t in enumerate(h['time']):
  if t<now-1800:continue
  out.append({'t':t,'temp':h['temperature_2m'][i],'pop':h['precipitation_probability'][i],'code':h['weather_code'][i]})
  if len(out)>=most:break
 return out
def services():
 names=['nimbo-centro','taller-agentes','taller-oido','nimbo-voz']
 return {n:command(['systemctl','--user','is-active',n]) or 'inactive' for n in names}
def failed():
 return {'user':command(['systemctl','--user','--failed','--no-legend','--plain']).splitlines(),'system':command(['systemctl','--failed','--no-legend','--plain']).splitlines()}
def docker():
 if not shutil.which('docker'):return {'ok':False,'items':[]}
 p=command(['docker','ps','-a','--format','{{json .}}'],5)
 # Docker ps vacío también es válido si el daemon responde.
 ok=bool(p) or bool(command(['docker','info','--format','{{.ServerVersion}}'],4))
 items=[]
 for l in p.splitlines():
  try:
   v=json.loads(l);items.append({'name':v['Names'],'state':v['State'],'status':v['Status'],'image':v['Image']})
  except Exception:pass
 return {'ok':ok,'items':items}
def sound():
 return command(['wpctl','get-volume','@DEFAULT_AUDIO_SINK@'])
def agent_log(state):
 return state.get('_last','')

def media():
 title=command(['playerctl','metadata','--format','{{artist}} · {{title}}'],2)
 return {'title':title.strip(' ·'),'status':command(['playerctl','status'],2)}
