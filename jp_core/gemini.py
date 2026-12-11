"""Gemini Developer API adapter; explicit model selection and local quota guard."""
import json
from contextlib import closing
import os
import re
import sqlite3
import time
import urllib.request
import urllib.error
from .ai import SYSTEM
from .commands import validate

class GeminiError(RuntimeError):
    pass

BASE = 'https://generativelanguage.googleapis.com/v1beta/'
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def request(key, path, payload=None):
    req = urllib.request.Request(BASE+path, headers={'x-goog-api-key':key,'Content-Type':'application/json'},
                                 data=None if payload is None else json.dumps(payload,ensure_ascii=False).encode())
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open(req,timeout=60) as r:
            raw=r.read(524289)
        if len(raw)>524288:
            raise ValueError('Response too large')
        return json.loads(raw)
    except urllib.error.HTTPError as e:
        raise GeminiError('Gemini HTTP '+str(e.code)) from None
    except urllib.error.URLError:
        raise GeminiError('Gemini connection failed') from None

def list_models(key, transport=request):
    result=[]; page=''
    from urllib.parse import urlencode
    for _ in range(20):
        data=transport(key,'models?'+urlencode({'pageSize':100, **({'pageToken':page} if page else {})}))
        result.extend({'id':m['name'].removeprefix('models/'),'name':m.get('displayName','')}
                      for m in data.get('models',[]) if 'generateContent' in m.get('supportedGenerationMethods',[]))
        page=data.get('nextPageToken')
        if not page: return result
    raise RuntimeError('Model listing incomplete')

class Usage:
    """Shared local SQLite ledger. Rolling 24h/60s limits, count attempts before request."""
    def __init__(self,path='gemini_usage.db',clock=time.time):
        self.path=path; self.clock=clock
        with closing(sqlite3.connect(path)) as c, c:
            c.execute('CREATE TABLE IF NOT EXISTS ai_usage(id INTEGER PRIMARY KEY, ts REAL, model TEXT, status TEXT, input_tokens INTEGER, output_tokens INTEGER)')
            columns={row[1] for row in c.execute('PRAGMA table_info(ai_usage)')}
            if 'duration_ms' not in columns:
                c.execute('ALTER TABLE ai_usage ADD COLUMN duration_ms INTEGER')
    def reserve(self,model,rpm,rpd):
        now=self.clock()
        with closing(sqlite3.connect(self.path)) as c, c:
            c.execute('BEGIN IMMEDIATE')
            for window,limit in ((60,rpm),(86400,rpd)):
                count=c.execute('SELECT count(*) FROM ai_usage WHERE ts>? AND model=?',(now-window,model)).fetchone()[0]
                if count>=limit: raise GeminiError('Local Gemini request quota reached')
            return c.execute('INSERT INTO ai_usage(ts,model,status) VALUES(?,?,?)',(now,model,'attempted')).lastrowid
    def finish(self,row,status,metadata=None,duration_ms=None):
        m=metadata or {}
        with closing(sqlite3.connect(self.path)) as c, c:
            c.execute('UPDATE ai_usage SET status=?,input_tokens=?,output_tokens=?,duration_ms=? WHERE id=?',
                      (status,m.get('promptTokenCount'),m.get('candidatesTokenCount'),duration_ms,row))

class GeminiParser:
    def __init__(self,model,usage,key=None,rpm=12,rpd=450,transport=request):
        if not re.fullmatch(r'gemini-[a-zA-Z0-9.-]+',model): raise ValueError('Use exact Gemini model ID from list')
        if type(rpm) is not int or type(rpd) is not int or not 1<=rpm<=12 or not 1<=rpd<=450:
            raise ValueError('Invalid local quota')
        self.key=key or os.environ.get('GEMINI_API_KEY')
        if not self.key: raise ValueError('Set GEMINI_API_KEY locally')
        self.model=model; self.usage=usage; self.rpm=rpm; self.rpd=rpd; self.transport=transport; self.disabled=False
    def parse(self,text,context):
        return self.generate(text,context,SYSTEM,validate)
    def generate(self,text,context,system,validator):
        if self.disabled: raise GeminiError('Gemini paused for this session: '+self.failure)
        if len(text)>2000: raise ValueError('Instruction too long')
        prompt=json.dumps({'context':context,'instruction':text},ensure_ascii=False)
        if len(prompt.encode())>24000: raise ValueError('Context too large')
        payload={'systemInstruction':{'parts':[{'text':system}]},
                 'contents':[{'role':'user','parts':[{'text':prompt}]}],
                 'generationConfig':{'responseMimeType':'application/json','maxOutputTokens':1024,'candidateCount':1}}
        schema=getattr(validator,'response_schema',None)
        if schema is not None:
            payload['generationConfig']['responseSchema']=schema
        row=self.usage.reserve(self.model,self.rpm,self.rpd)
        metadata={}
        started=time.monotonic()
        stage='transport'
        try:
            data=self.transport(self.key,'models/'+self.model+':generateContent',payload)
            stage='response format'
            metadata=data.get('usageMetadata',{})
            candidate=data['candidates'][0]
            if candidate.get('finishReason')!='STOP':
                reason=candidate.get('finishReason')
                stage='finish reason '+(reason if reason in ('MAX_TOKENS','SAFETY','RECITATION','OTHER','BLOCKLIST','PROHIBITED_CONTENT','SPII') else 'unknown')
                raise ValueError('Incomplete response')
            raw=''.join(p.get('text','') for p in candidate['content']['parts'] if not p.get('thought'))
            stage='command validation'
            validator(raw)
            self.usage.finish(row,'ok',metadata,round((time.monotonic()-started)*1000))
            return raw
        except Exception as exc:
            if stage=='command validation' and isinstance(exc,ValueError) and getattr(validator,'nonexecuting_plan',False):
                # Reject the entire non-executable proposal; retain quota accounting.
                # Never expose model text or untrusted exception details.
                allowed={'Invalid plan structure','Invalid plan choice','Invalid plan reason','Invalid plan steps','Invalid step count','Duplicate key'}
                reason=str(exc) if str(exc) in allowed else 'Invalid JSON or plan format'
                self.usage.finish(row,'failed',metadata,round((time.monotonic()-started)*1000))
                raise GeminiError('Plan validation rejected: '+reason+'; no plan saved; retry manually') from None
            self.disabled=True
            self.failure=str(exc) if isinstance(exc,GeminiError) else stage+' ('+type(exc).__name__+')'
            self.usage.finish(row,'failed',metadata,round((time.monotonic()-started)*1000))
            raise GeminiError(self.failure+'; paused for session') from None
