"""Local-only review and approval server. No cloud credentials or paid API."""
import base64, copy, datetime, difflib, hashlib, io, json, os, re, secrets, sys, webbrowser, zipfile
import xml.etree.ElementTree as ET
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from build import articles, save, ROOT
import pdfplumber
TOKEN=secrets.token_urlsafe(32)
PENDING={}
def load():return json.loads((ROOT/'data/catalog.json').read_text(encoding='utf-8'))
def extract(raw,ext):
    if ext=='.pdf':
        with pdfplumber.open(io.BytesIO(raw)) as p:
            if len(p.pages)>300:raise ValueError('개별 규정 PDF는 300쪽 이하만 처리합니다.')
            return [(i+1,x.extract_text() or '') for i,x in enumerate(p.pages)]
    if ext=='.hwpx':
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if sum(x.file_size for x in z.infolist())>60_000_000:raise ValueError('압축 해제 크기가 너무 큽니다.')
            names=sorted((n for n in z.namelist() if re.fullmatch(r'Contents/section\d+\.xml',n)),key=lambda n:int(re.search(r'\d+',n)[0]))
            pp=[]
            for i,n in enumerate(names):
                tree=ET.fromstring(z.read(n)); lines=[]
                for el in tree.iter():
                    if el.tag.endswith('}p'):
                        s=''.join(t.text or '' for t in el.iter() if t.tag.endswith('}t'))
                        if s:lines.append(s)
                pp.append((i+1,'\n'.join(lines)))
            return pp
    raise ValueError('PDF 또는 HWPX만 지원합니다. HWP는 HWPX/PDF로 저장하세요.')
def stage(data):
    db=load(); old=next(r for r in db['rules'] if r['id']==data['rule'])
    if data.get('kind')!='full':raise ValueError('일부개정문 자동 병합은 지원하지 않습니다. 개정이 반영된 규정 전문을 준비하세요.')
    effective=datetime.date.fromisoformat(data['effective'])
    today=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).date()
    if effective>today:raise ValueError('시행예정 규정은 현재 수록본으로 승인할 수 없습니다. 시행일 이후 처리하세요.')
    if effective<datetime.date.fromisoformat(old.get('effective') or db['baseline']):raise ValueError('현재 수록본보다 이전 시행일입니다. 과거 자료로 덮어쓸 수 없습니다.')
    if not data.get('reviewer','').strip() or not data.get('reason','').strip():raise ValueError('검토자와 개정 사유를 입력하세요.')
    raw=base64.b64decode(data['content'],validate=True)
    if not raw or len(raw)>20_000_000:raise ValueError('파일은 20MB 이하만 지원합니다.')
    ext=Path(data['filename']).suffix.lower(); pp=extract(raw,ext)
    text='\n'.join(t for _,t in pp)
    title_lines=[s.strip() for s in text.splitlines()[:12] if s.strip()]
    title_candidates={re.sub(r'\s','',''.join(title_lines[i:i+k])) for i in range(len(title_lines)) for k in (1,2,3)}
    if re.sub(r'\s','',old['name']) not in title_candidates:raise ValueError('선택한 규정명과 문서 제목이 일치하지 않습니다. 다른 규정으로 갱신할 수 없습니다.')
    aa=articles(pp)
    if not aa or len(text)<100:raise ValueError('조문 텍스트를 추출하지 못했습니다. 스캔 PDF는 OCR 후 다시 저장하세요.')
    if len({a['key'] for a in aa})!=len(aa):raise ValueError('중복 조문 번호가 있습니다. 추출 결과를 정리한 전문 PDF로 다시 시도하세요.')
    prior={a['key']:a for a in old['articles']}; after={a['key']:a for a in aa}
    removed=sorted(set(prior)-set(after));added=sorted(set(after)-set(prior));changed=[k for k in prior.keys()&after.keys() if prior[k]['text']!=after[k]['text']]
    warnings=[]
    if removed:warnings.append('기존 조문 누락/삭제: '+', '.join(removed))
    if len(aa)<len(prior)*.7:warnings.append('조문 수가 30% 이상 감소했습니다. 전문 여부를 반드시 확인하세요.')
    digest=hashlib.sha256(raw).hexdigest(); sid=secrets.token_hex(12)
    new=copy.deepcopy(old);new.update({'version':str(effective)+' 승인본','effective':str(effective),'source':'sources/'+old['id']+'-'+digest[:16]+ext,'offset':0,'start':1,'end':len(pp),'pageKind':'section' if ext=='.hwpx' else 'page','articles':aa,'pages':[{'page':n,'text':t} for n,t in pp],'sha256':digest,'approvedBy':data['reviewer'].strip(),'reason':data['reason'].strip()})
    oldtext='\n'.join(p['text'] for p in (old['articles']+old['pages'] if old.get('sourceKind')=='official-html' else old['pages']));diff='\n'.join(difflib.unified_diff(oldtext.splitlines(),text.splitlines(),fromfile='기존 수록본',tofile='업로드 전문',lineterm=''))
    PENDING[sid]={'new':new,'old':old,'raw':raw,'digest':hashlib.sha256((ROOT/'data/catalog.json').read_bytes()).hexdigest()}
    # A replacement PDF/HWPX is a locally approved source, not the previously collected HTML.
    new['sourceKind']='approved-file'
    new['status']='official'
    for key in ('statusNote','officialUrl','officialHistory','retrievedAt','revised','sourceSha256','historyLabels'):
        new.pop(key,None)
    return {'stage':sid,'name':old['name'],'oldCount':len(prior),'newCount':len(aa),'added':added,'removed':removed,'changed':sorted(changed),'warnings':warnings,'diff':diff,'text':text,'pageKind':new['pageKind']}
def approve(data):
    if data.get('confirmed') is not True:raise ValueError('원문 및 변경 내용 확인이 필요합니다.')
    item=PENDING.get(data['stage'])
    if not item:raise ValueError('검토 자료가 만료되었습니다. 다시 업로드하세요.')
    if hashlib.sha256((ROOT/'data/catalog.json').read_bytes()).hexdigest()!=item['digest']:raise ValueError('검토 중 데이터가 변경되었습니다. 다시 비교하세요.')
    db=load();new=item['new'];old=copy.deepcopy(item['old']);history=old.pop('history',[])
    new['history']=history+[old];new['approvedAt']=datetime.datetime.now(datetime.timezone.utc).isoformat()
    for i,r in enumerate(db['rules']):
        if r['id']==new['id']:db['rules'][i]=new;break
    # Write an immutable backup before any change, retaining all original sources.
    backups=ROOT/'backups';backups.mkdir(exist_ok=True)
    (backups/(item['digest']+'.json')).write_bytes((ROOT/'data/catalog.json').read_bytes())
    (ROOT/new['source']).write_bytes(item['raw']);save(db);PENDING.pop(data['stage'])
    return {'ok':True,'source':new['source'],'message':'이 PC의 수록본을 갱신했습니다. GitHub에 data 파일 2개와 새 sources 파일을 올려야 전체 이용자에게 반영됩니다.'}
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw):super().__init__(*a,directory=str(ROOT),**kw)
    def log_message(self,*args):pass
    def do_POST(self):
        try:
            if self.headers.get('X-Admin-Token')!=TOKEN:raise ValueError('로컬 관리자 실행 링크에서만 승인할 수 있습니다.')
            if self.headers.get('Host')!='127.0.0.1:'+str(self.server.server_port):raise ValueError('잘못된 호스트')
            origin=self.headers.get('Origin')
            if origin and origin!='http://127.0.0.1:'+str(self.server.server_port):raise ValueError('잘못된 요청 출처')
            size=int(self.headers.get('Content-Length','0'))
            if size>28_000_000:raise ValueError('업로드 크기 제한 초과')
            data=json.loads(self.rfile.read(size))
            if self.path=='/api/stage':result=stage(data)
            elif self.path=='/api/approve':result=approve(data)
            else:raise ValueError('지원하지 않는 요청')
            self.reply(200,result)
        except Exception as e:self.reply(400,{'error':str(e)})
    def reply(self,status,obj):
        raw=json.dumps(obj,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(raw)
if __name__=='__main__':
    server=HTTPServer(('127.0.0.1',0),Handler)
    url='http://127.0.0.1:'+str(server.server_port)+'/admin.html#'+TOKEN
    print('Local admin running. Close this window to stop.',flush=True)
    webbrowser.open(url)
    server.serve_forever()
