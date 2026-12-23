"""Conservative reconciliation: transient compositor snapshots must not erase spaces."""
import time
class Presence:
 def __init__(self,clock=time.monotonic,grace=12):
  self.clock=clock;self.grace=grace;self.missing={};self.generation=0;self.after=0
 def settle(self,seconds=3):
  self.generation+=1;self.after=self.clock()+seconds;self.missing.clear()
 def ready(self):return self.clock()>=self.after
 def absent(self,known,live):
  now=self.clock();gone=[]
  if not self.ready():return gone
  for key in list(self.missing):
   if key in live or key not in known:self.missing.pop(key,None)
  for key in set(known)-set(live):
   first,count=self.missing.get(key,(now,0));count+=1;self.missing[key]=(first,count)
   if count>=3 and now-first>=self.grace:gone.append(key);self.missing.pop(key,None)
  return gone
