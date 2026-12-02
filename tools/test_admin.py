"""Runs against a temporary copy; never changes the shipped catalog."""
import base64, copy, io, json, tempfile, zipfile
from pathlib import Path
import admin_server as a
import build
from sync_laws import parse
import xml.etree.ElementTree as ET
real=build.ROOT; db=a.load()
with tempfile.TemporaryDirectory() as td:
    a.ROOT=build.ROOT=Path(td)
    (a.ROOT/'data').mkdir();(a.ROOT/'sources').mkdir();build.save(db)
    r=next(r for r in db['rules'] if r['id']=='r0248')
    fixture=next((h for h in r.get('history',[]) if h['source'].endswith('.pdf')),r)
    raw=(real/fixture['source']).read_bytes()
    data={'rule':r['id'],'kind':'full','effective':'2026-08-01','reviewer':'TEST','reason':'test only','filename':'test.pdf','content':base64.b64encode(raw).decode()}
    before=(a.ROOT/'data/catalog.json').read_bytes();stage=a.stage(data)
    assert (a.ROOT/'data/catalog.json').read_bytes()==before,'preview must not mutate'
    assert stage['newCount']==12
    a.approve({'stage':stage['stage'],'confirmed':True});after=a.load()
    new=next(x for x in after['rules'] if x['id']==r['id'])
    assert len(new['history'])==len(r.get('history',[]))+1 and new['history'][-1]['articles']==r['articles']
    assert new['sourceKind']=='approved-file' and 'retrievedAt' not in new
    assert [x for x in after['rules'] if x['id']!=r['id']]==[x for x in db['rules'] if x['id']!=r['id']]
    assert (a.ROOT/new['source']).read_bytes()==raw
    for field,value in [('kind','partial'),('rule','r0009'),('effective','2099-01-01'),('effective','2020-01-01')]:
        bad={**data,field:value}
        try:a.stage(bad)
        except (ValueError,StopIteration):pass
        else:raise AssertionError('must reject '+field)
    # Minimal HWPX fixture tests namespaced paragraph extraction without invented PDF pages.
    z=io.BytesIO()
    with zipfile.ZipFile(z,'w') as f:f.writestr('Contents/section0.xml','<s xmlns:hp="http://www.hancom.co.kr/hwpml/2011/paragraph"><hp:p><hp:run><hp:t>제1조(목적) 검증용 문장</hp:t></hp:run></hp:p></s>')
    pp=a.extract(z.getvalue(),'.hwpx');assert pp==[(1,'제1조(목적) 검증용 문장')]
    xml=ET.fromstring('<법령><기본정보><법령명_한글>검증용법</법령명_한글><시행일자>20260101</시행일자></기본정보><조문><조문단위><조문번호>1</조문번호><조문여부>조문</조문여부><조문내용>제1조 본문</조문내용><항><항내용>하위 항</항내용></항></조문단위></조문></법령>')
    law=parse(xml);assert law['effective']=='20260101' and '하위 항' in law['articles'][0]['text']
    try:parse(ET.fromstring('<error/>'))
    except ValueError:pass
    else:raise AssertionError('error response must reject')
print('Approval isolation, history, partial/mismatch/date rejection, HWPX, law parser: passed')
