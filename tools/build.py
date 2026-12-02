"""Reproducible PDF ingestion. pip install pdfplumber pypdf"""
import json, re, sys, hashlib
from pathlib import Path
import pdfplumber
from pypdf import PdfReader, PdfWriter
ROOT = Path(__file__).resolve().parents[1]
def save(db):
    raw=json.dumps(db,ensure_ascii=False,separators=(',',':'))
    for name,content in [('catalog.json',raw),('catalog.js','window.CATALOG='+raw+';')]:
        temp=ROOT/'data'/(name+'.tmp');temp.write_text(content,encoding='utf-8');temp.replace(ROOT/'data'/name)
def articles(pages):
    out=[]; current=None; appendix=False
    for number,text in pages:
        for line in text.splitlines():
            if re.match(r'^부\s*칙',line): appendix=True
            m=re.match(r'^(제\s*\d+\s*조(?:의\s*\d+)?)\s*\(((?:[^()]|\([^()]*\))*)\)',line)
            if m and re.match(r'^(부터|까지|에서|에\s*따|의\s)',line[m.end():]):m=None
            if m and not appendix:
                current={'key':re.sub(r'\s','',m[1]),'title':m[2],'text':'','page':number,'endPage':number}
                out.append(current)
            if current and not appendix:
                current['text']+=line+'\n';current['endPage']=number
    counts={}
    for a in out:counts[a['key']]=counts.get(a['key'],0)+1
    for a in out:
        if counts[a['key']]>1:a['warning']='동일 조문 번호가 중복 추출되었습니다. 원문 확인 필요'
    return out
def main(path):
    path=Path(path); digest=hashlib.sha256(path.read_bytes()).hexdigest()
    cache=ROOT.parent.parent/'work'/('pages-'+digest[:16]+'.json')
    cache.parent.mkdir(parents=True,exist_ok=True)
    with pdfplumber.open(path) as pdf:
        toc=[]; pending=''
        for p in pdf.pages[2:6]:
            for box in [(0,0,p.width/2,p.height),(p.width/2,0,p.width,p.height)]:
                text=p.crop(box).extract_text() or ''
                for line in text.splitlines():
                    if '국립창원대학교' in line: pending=line
                    elif pending: pending+=' '+line
                    if pending:
                        m=re.search(r'[·.]{2,}\s*(\d+)\s*$',pending)
                        if m:
                            toc.append({'name':re.sub(r'[·.]{2,}.*','',pending).strip(),'start':int(m[1])});pending=''
        toc.sort(key=lambda r:r['start'])
        if cache.exists(): pages=json.loads(cache.read_text(encoding='utf-8'))
        else:
            pages=[]
            for i,p in enumerate(pdf.pages):
                # Header/footer are excluded geometrically; original page remains authoritative.
                pages.append(p.crop((0,65,p.width,p.height-40)).extract_text() or '')
                p.close()
                if i%100==0: print('Extracted',i,flush=True)
            cache.write_text(json.dumps(pages,ensure_ascii=False),encoding='utf-8')
    reader=PdfReader(path); rules=[]
    for i,t in enumerate(toc):
        end=toc[i+1]['start']-1 if i+1<len(toc) else len(pages)
        rid='r'+str(t['start']).zfill(4); dest='sources/'+rid+'-20260801.pdf'
        writer=PdfWriter()
        for p in range(t['start']-1,end):writer.add_page(reader.pages[p])
        with (ROOT/dest).open('wb') as f:writer.write(f)
        pp=[]
        for n in range(t['start']-1,end):
            lines=pages[n].splitlines()
            if lines and lines[-1].strip()==str(n+1):lines.pop()
            pp.append((n+1,'\n'.join(lines)))
        rules.append({'id':rid,'name':t['name'],'version':'2026-08-01 기준본','effective':None,'source':dest,'offset':t['start']-1,'start':t['start'],'end':end,'articles':articles(pp),'pages':[{'page':n,'text':tx} for n,tx in pp],'history':[]})
    db={'schema':1,'baseline':'2026-08-01','originalName':path.name,'originalSha256':hashlib.sha256(path.read_bytes()).hexdigest(),'pageCount':len(pages),'rules':rules,'laws':[]}
    save(db)
    print('Rules',len(rules),'Articles',sum(len(r['articles']) for r in rules),flush=True)
if __name__=='__main__':main(sys.argv[1])

