"""Optional authenticated snapshot import; no browser CORS dependency.
Set LAW_OC in your environment. python tools/sync_laws.py 고등교육법
An approved response is required; errors never replace existing snapshots.
"""
import datetime, json, os, sys, urllib.parse, urllib.request, xml.etree.ElementTree as ET
from build import ROOT, save
def request(endpoint,**params):
    params.update(OC=os.environ['LAW_OC'],target='eflaw',type='XML')
    url='https://www.law.go.kr/DRF/'+endpoint+'?'+urllib.parse.urlencode(params)
    with urllib.request.urlopen(url,timeout=40) as r:raw=r.read()
    return ET.fromstring(raw)
def parse(root):
    name=root.findtext('.//법령명_한글');effective=root.findtext('.//기본정보/시행일자')
    if not name or not effective:raise ValueError('인증/법령 본문 응답을 확인하세요. 저장하지 않았습니다.')
    aa=[]
    for el in root.findall('.//조문단위'):
        if el.findtext('조문여부')!='조문':continue
        number=el.findtext('조문번호');branch=el.findtext('조문가지번호')
        key='제'+str(int(number))+'조'+('의'+str(int(branch)) if branch and int(branch) else '')
        texts=[x.text for x in el.iter() if x.tag in ('조문내용','항내용','호내용','목내용') and x.text]
        aa.append({'key':key,'title':el.findtext('조문제목') or '', 'text':'\n'.join(texts),'effective':el.findtext('조문시행일자') or effective})
    if not aa:raise ValueError('조문이 없는 응답입니다. 저장하지 않았습니다.')
    return {'name':name,'effective':effective,'retrievedAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),'articles':aa,'url':'https://www.law.go.kr/법령/'+urllib.parse.quote(name),'status':'조회 시점 현행 스냅샷; 실시간 아님'}
def main(names):
    if not os.getenv('LAW_OC'):raise ValueError('LAW_OC 환경변수에 승인된 API 인증값을 설정하세요. 공개 파일에 기록하지 마세요.')
    db=json.loads((ROOT/'data/catalog.json').read_text(encoding='utf-8')); updated=[]
    for name in names:
        root=request('lawSearch.do',query=name,nw=3,display=100)
        candidates=[x for x in root.findall('.//law') if x.findtext('법령명한글')==name]
        if len(candidates)!=1:raise ValueError('정확히 일치하는 현행 법령이 하나가 아닙니다: '+name)
        lid=candidates[0].findtext('법령ID')
        if not lid:raise ValueError('법령 ID 없음')
        law=parse(request('lawService.do',ID=lid))
        if law['name']!=name:raise ValueError('법령명이 일치하지 않습니다.')
        updated.append(law)
    db['laws']=[x for x in db.get('laws',[]) if x['name'] not in names]+updated
    save(db);print('Saved',len(updated),'official snapshots. Publish data/catalog.json and data/catalog.js.')
if __name__=='__main__':
    try:main(sys.argv[1:] or ['고등교육법'])
    except Exception as e:print('동기화 실패:',str(e));sys.exit(1)

