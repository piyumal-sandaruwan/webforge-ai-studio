"""Local V8 dashboard. One active AI task; explicit human actions only."""
import json, secrets, threading, time, functools
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import studio as s
ROOT=Path(__file__).resolve().parent
PORT=8765; TOKEN=secrets.token_urlsafe(32); LOCK=threading.RLock()
RUN={'status':'idle'}; CANCEL=threading.Event(); PREVIEW=None

def begin(pid,action,detail=''):
    global CANCEL,RUN
    with LOCK:
        if RUN['status'] in ('running','cancelling'): raise ValueError('A task is already running')
        CANCEL=threading.Event(); flag=CANCEL
        RUN={'status':'running','project':pid,'action':action,'result':None}
        def worker():
            try:
                if action=='plan': result=s.plan(pid,detail,flag)
                elif action=='build': result=s.build(pid,flag)
                elif action in ('qa','qa-ai'):
                    from qa_agent import browser_tests
                    from datetime import datetime
                    out=s.work(pid).parent/'reports'/('qa-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')); out.mkdir(parents=True)
                    result={'tests':browser_tests(s.sources(pid),out),'scope':'Basic static-site browser checks; not full acceptance testing.'}
                    if action=='qa-ai' and not flag.is_set():
                        result['ai_review']=s.llm(pid,'QA Engineer','Return JSON with review and recommendations. Use observed results only; do not claim untested functionality passed.',json.dumps(result),flag,1000)
                    (out/'report.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
                elif action in ('security','security-ai'):
                    from security_agent import scan_sources
                    # local scanner must be able to inspect suspected embedded secrets, without sending them anywhere.
                    p=s.work(pid); src={n:s.safe_path(p,n).read_text(encoding='utf-8') if s.safe_path(p,n).is_file() else '' for n in s.FILES}
                    result=scan_sources(src)
                    if action=='security-ai' and not flag.is_set():
                        result['ai_review']=s.llm(pid,'Cybersecurity Engineer','Return JSON with defensive recommendations and review limitations. Use scanner metadata only, no secret values. Do not claim security certification.',json.dumps(result),flag,1000)
                    from datetime import datetime
                    out=p.parent/'reports'/('security-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')); out.mkdir(parents=True)
                    (out/'report.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
                elif action=='advice': result=s.llm(pid,'DevOps Advisor','Return JSON with deployment_advice (string). Advice only; no execution, no secrets. Static demo context.',json.dumps({'plan':s.project(pid)['plan'],'question':detail}),flag,1200)
                else: raise ValueError('Unknown task')
                with LOCK: RUN.update(status='cancelled' if flag.is_set() else 'finished',result=None if flag.is_set() else result)
            except Exception as e:
                # Do not expose raw third-party exception payloads.
                msg=str(e) if isinstance(e,(s.Blocked,ValueError,RuntimeError)) else type(e).__name__
                try: s.guard(pid,msg)
                except Exception: msg='Operation failed; sensitive error suppressed.'
                with LOCK: RUN.update(status='cancelled' if flag.is_set() else 'error',result=msg[:300])
        threading.Thread(target=worker,daemon=True).start()

def stop_preview():
    global PREVIEW
    if PREVIEW: PREVIEW.shutdown(); PREVIEW.server_close(); PREVIEW=None

def preview(pid):
    global PREVIEW
    stop_preview(); src=s.sources(pid)
    if not all(src.values()): raise ValueError('Build demo first')
    # Serve an immutable snapshot of only three approved files, not .env or the repository.
    class Site(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def do_GET(self):
            if self.headers.get('Host')!='127.0.0.1:8766': self.send_error(403); return
            name=self.path.split('?')[0].lstrip('/') or 'index.html'
            if name not in src: self.send_error(404); return
            b=src[name].encode(); self.send_response(200); self.send_header('Content-Type',{'index.html':'text/html','style.css':'text/css','script.js':'application/javascript'}[name]+'; charset=utf-8'); self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'none'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'"); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b)
    PREVIEW=ThreadingHTTPServer(('127.0.0.1',8766),Site); threading.Thread(target=PREVIEW.serve_forever,daemon=True).start(); return 'http://127.0.0.1:8766/'

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def reply(self,obj,status=200,ctype='application/json'):
        b=obj if isinstance(obj,bytes) else json.dumps(obj,ensure_ascii=False).encode(); self.send_response(status); self.send_header('Content-Type',ctype); self.send_header('Content-Length',str(len(b))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('X-Frame-Options','DENY'); self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"); self.end_headers(); self.wfile.write(b)
    def host(self): return self.headers.get('Host')==f'127.0.0.1:{PORT}'
    def auth(self): return self.host() and secrets.compare_digest(self.headers.get('X-Studio-Token',''),TOKEN)
    def do_GET(self):
        if not self.host(): return self.reply({'error':'Invalid host'},403)
        if self.path=='/': return self.reply((ROOT/'ui/index.html').read_text(encoding='utf-8').replace('__TOKEN__',TOKEN).encode(),ctype='text/html; charset=utf-8')
        if self.path in ('/app.js','/style.css'): return self.reply((ROOT/'ui'/self.path[1:]).read_bytes(),ctype='application/javascript' if self.path.endswith('.js') else 'text/css')
        if not self.auth(): return self.reply({'error':'Unauthorized'},403)
        if self.path=='/api/state':
            with LOCK: return self.reply({'projects':s.projects(),'usage':s.usage(),'run':dict(RUN),'preview':PREVIEW is not None})
        if self.path.startswith('/api/env/'): 
            try: return self.reply(s.env_status(self.path.rsplit('/',1)[1])[0])
            except Exception: return self.reply({'error':'Unable to inspect environment'},400)
        return self.reply({'error':'Not found'},404)
    def do_POST(self):
        if not self.auth() or self.headers.get('Origin')!=f'http://127.0.0.1:{PORT}': return self.reply({'error':'Unauthorized'},403)
        if self.path!='/api/action': return self.reply({'error':'Not found'},404)
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=50000: raise ValueError('Invalid body size')
            d=json.loads(self.rfile.read(n)); a=d['action']; pid=d.get('project',''); text=d.get('text','')
            with LOCK:
                if a=='stop': CANCEL.set(); RUN['status']='cancelling' if RUN['status']=='running' else RUN['status']; return self.reply({'result':'Cancellation requested; active API/browser call may finish first.'})
                if RUN['status'] in ('running','cancelling'): raise ValueError('Wait for active task or request cancellation')
                if a=='create': result=s.create(d['name'],d.get('repo',''),d.get('provider','groq'))
                elif a in ('plan','build','qa','qa-ai','security','security-ai','advice'):
                    s.project(pid); begin(pid,a,text); result='Task started'
                elif a=='approve':
                    if s.project(pid)['status']!='awaiting_approval': raise ValueError('Resolve PM questions first')
                    s.update(pid,status='approved'); result='Plan approved'
                elif a=='feedback': s.guard(pid,text); s.update(pid,feedback=text,status='new'); result='Feedback saved; create next sprint plan'
                elif a=='check-env':
                    missing=[x['name'] for x in s.env_status(pid)[0] if not x['configured']]
                    result={'missing':missing,'next':'Supply missing values in Environment Manager when required by your current task.' if missing else 'No missing discovered variables. Runtime connectivity not verified.'}
                elif a=='env': s.save_env(pid,d['key'],d['value']); result='Variable saved; value hidden'
                elif a=='preview':
                    if d.get('confirmed') is not True: raise ValueError('Review code before preview')
                    result=preview(pid)
                elif a=='stop-preview': stop_preview(); result='Preview stopped'
                elif a in ('status','diff','branch','commit','push'):
                    if a in ('branch','commit','push') and d.get('confirmed') is not True: raise ValueError('Explicit confirmation required')
                    if a=='commit': s.guard(pid,text)
                    result=s.git_action(pid,a,text)
                    s.guard(pid,result)
                else: raise ValueError('Unknown action')
            return self.reply({'result':result})
        except Exception as e:
            msg=str(e) if isinstance(e,(ValueError,RuntimeError,s.Blocked)) else type(e).__name__
            try:
                if 'pid' in locals() and pid: s.guard(pid,msg)
            except Exception: msg='Operation blocked; inspect local configuration.'
            return self.reply({'error':msg[:300]},400)

if __name__=='__main__':
    server=ThreadingHTTPServer(('127.0.0.1',PORT),Handler)
    print(f'WebForge AI Studio V8: http://127.0.0.1:{PORT}',flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: CANCEL.set(); stop_preview(); server.server_close()
