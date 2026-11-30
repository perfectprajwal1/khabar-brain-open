"""Optional Agnes illustrative clip discovery. One create, resumable polling, no automatic approval."""
import hashlib,json,os,time,urllib.request,urllib.error,urllib.parse,sys,subprocess
from pathlib import Path
BASE='https://apihub.agnes-ai.com'
MODEL='agnes-video-2.5-flash'

class ProviderRefused(Exception):
    """Agnes cleanly refused before any task existed (e.g. queue full). Safe to try on a later run."""

def request(path,key,payload=None):
    req=urllib.request.Request(BASE+path,data=json.dumps(payload).encode() if payload else None,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'})
    try:
        with urllib.request.urlopen(req,timeout=45) as r:return json.load(r)
    except urllib.error.HTTPError as e:
        # Never include request headers or credentials in diagnostics.
        try:body=json.loads(e.read()or b'{}')
        except Exception:body={}
        if e.code==503 and body.get('code')=='video_queue_full':
            raise ProviderRefused('Agnes queue full: clean refusal before create, next run may retry') from None
        raise RuntimeError('Agnes HTTP'+str(e.code)+': stopped, no automatic retry') from None

def prepare(folder,key,call=request,sleep=time.sleep,max_polls=15):
    folder=Path(folder);out=folder/'agnes';out.mkdir(exist_ok=True)
    state=out/'state.json'
    if not key:
        report={'status':'disabled-no-key','rendered':False};state.write_text(json.dumps(report));return report
    t=json.loads((folder/'timeline.json').read_text());topic=t.get('topic_label','Science')
    # Only public topic labels, no face, voice, source pages or private user context.
    prompt='Educational CGI illustration of '+topic+'. Single clear subject, physically plausible scene, gentle camera movement, vertical composition. No text, numbers, labels, people or logos. Artistic illustration, not documentary evidence.'
    if state.exists():r=json.loads(state.read_text())
    else:r={}
    if '--reset-stopped' in sys.argv and r.get('status')=='provider-stopped' and not r.get('id'):
        # Manual recovery only: operator judged the stopped create never reached the provider.
        r={};state.write_text(json.dumps(r))
    if not r.get('id'):
        # Save intent BEFORE create. A lost response cannot safely be retried.
        if r.get('status') in ('create-started','provider-stopped'):raise RuntimeError('Agnes prior create stopped or outcome unknown; do not duplicate (use --reset-stopped deliberately to clear)')
        if r.get('status')!='provider-refused':
            r={'status':'create-started','rendered':False,'prompt':prompt};state.write_text(json.dumps(r,indent=2))
        try:r.update(call('/v1/videos',key,{'model':MODEL,'prompt':prompt,'seconds':'5','mode':'text','size':'720P','aspect_ratio':'9:16'}))
        except ProviderRefused as e:
            r.update(status='provider-refused',rendered=False,error=str(e));state.write_text(json.dumps(r,indent=2));return r
        except Exception as e:
            r.update(status='provider-stopped',error=str(e));state.write_text(json.dumps(r,indent=2));raise
        if not r.get('id'):raise RuntimeError('Agnes missing task id, do not retry create')
        state.write_text(json.dumps(r,indent=2))
    for _ in range(max_polls):
        if r.get('status') in ('completed','failed','cancelled'):break
        sleep(20)
        r.update(call('/agnesapi?'+urllib.parse.urlencode({'video_id':r['id'],'model_name':MODEL}),key));state.write_text(json.dumps(r,indent=2))
    if r.get('status')=='completed':
        u=r.get('url','');p=urllib.parse.urlparse(u)
        if p.scheme!='https' or p.hostname!='platform-outputs.agnes-ai.space':raise ValueError('Unrecognized Agnes media host')
        dest=out/'candidate.mp4'
        if not dest.exists():
            with urllib.request.urlopen(u,timeout=60) as response:
                data=response.read(30_000_001)
            if len(data)>30_000_000:raise ValueError('Agnes candidate exceeds30MB cap')
            dest.write_bytes(data)
        sheet=out/'contact.jpg'
        subprocess.run(['ffmpeg','-v','error','-y','-i',str(dest),'-vf','fps=1,scale=240:-1,tile=3x2','-frames:v','1',str(sheet)],check=True)
        r['contact_sheet']=str(sheet)
        r.update(file=str(dest),sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),frames_reviewed=False,rendered=False,review_required='Inspect entities, motion, text safe areas and rights; never use as factual event evidence')
    state.write_text(json.dumps(r,indent=2));return r

if __name__=='__main__':
    r=prepare(sys.argv[1],os.environ.get('AGNES_API_KEY'))
    print('Agnes candidate status:',r['status'],'; rendered:',r.get('rendered',False))
