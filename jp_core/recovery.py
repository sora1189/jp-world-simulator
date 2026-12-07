"""Bounded recovery for explicitly configured free-tier Gemini models."""
import time
from .gemini import GeminiError

TRANSIENT = {'Gemini HTTP 503','Gemini HTTP 502','Gemini HTTP 504','Gemini connection failed'}

class ResilientParser:
    def __init__(self,primary,backup=None,clock=time.monotonic,sleep=time.sleep):
        self.models=[primary]+([backup] if backup else [])
        self.clock=clock; self.sleep=sleep; self.until={}; self.last_model=None
    def reconnect(self):
        # Manual reset of transient cooldown only; quotas and hard failures stay intact.
        self.until.clear()
    def parse(self,text,context):
        return self._run(lambda p:p.parse(text,context))
    def generate(self,text,context,system,validator):
        return self._run(lambda p:p.generate(text,context,system,validator))
    def _run(self,invoke):
        self.last_model=None
        for p in self.models:
            if p.disabled and getattr(p,'failure',None) not in TRANSIENT:
                raise GeminiError('Hard failure: '+p.failure)
            if self.clock()<self.until.get(p.model,0):
                continue
            for attempt in range(2):
                if p.disabled:
                    p.disabled=False
                try:
                    raw=invoke(p)
                    self.last_model=p.model
                    return raw
                except GeminiError:
                    if not p.disabled or p.failure not in TRANSIENT:
                        raise
                    if attempt==0:
                        self.sleep(2)
                    else:
                        self.until[p.model]=self.clock()+60
        raise GeminiError('Gemini temporarily unavailable; use offline or /reconnect')
