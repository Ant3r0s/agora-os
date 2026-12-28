"""Cliente MCP stdio de vida limitada; no abre puertos de control de escritorio."""
import json,subprocess,selectors,os,time
from pathlib import Path
BINARY=Path.home()/'.local/share/nimbo-integraciones/bin/computer-use-linux'
class Client:
 def __init__(self):
  self.proc=subprocess.Popen([str(BINARY),'mcp'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,bufsize=0)
  self.number=0;self.buffer=b'';self.selector=selectors.DefaultSelector();self.selector.register(self.proc.stdout,selectors.EVENT_READ)
  self.call('initialize',{'protocolVersion':'2024-11-05','capabilities':{},'clientInfo':{'name':'Ágora','version':'1.0'}})
  self.send({'jsonrpc':'2.0','method':'notifications/initialized'})
 def send(self,data):self.proc.stdin.write(json.dumps(data).encode()+b'\n');self.proc.stdin.flush()
 def call(self,method,params=None,timeout=45):
  self.number+=1;number=self.number;self.send({'jsonrpc':'2.0','id':number,'method':method,'params':params or {}});until=time.monotonic()+timeout
  while time.monotonic()<until:
   if b'\n' not in self.buffer:
    if not self.selector.select(min(1,max(.01,until-time.monotonic()))):continue
    piece=os.read(self.proc.stdout.fileno(),65536)
    if not piece:raise RuntimeError('El control de escritorio terminó')
    self.buffer+=piece
    if len(self.buffer)>12_000_000:raise RuntimeError('Respuesta de escritorio excesiva')
   while b'\n' in self.buffer:
    line,self.buffer=self.buffer.split(b'\n',1)
    if not line.strip():continue
    reply=json.loads(line)
    if reply.get('id')!=number:continue
    if 'error' in reply:raise RuntimeError(str(reply['error'])[:500])
    return reply.get('result',{})
  raise TimeoutError('El control de escritorio no respondió a tiempo')
 def tool(self,name,args):return self.call('tools/call',{'name':name,'arguments':args},120)
 def close(self):
  self.selector.close()
  if self.proc.poll() is None:
   self.proc.terminate()
   try:self.proc.wait(timeout=3)
   except subprocess.TimeoutExpired:self.proc.kill();self.proc.wait()
 def __enter__(self):return self
 def __exit__(self,*_):self.close()
