const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const root=path.resolve(__dirname,'..'),db=JSON.parse(fs.readFileSync(path.join(root,'data/catalog.json'),'utf8')),E=require('../engine.js');
assert.equal(new Set(db.rules.map(r=>r.id)).size,db.rules.length);
assert.equal(db.sync.officialRecords,375);assert.equal(db.sync.matchedBaseline,166);
assert.equal(db.rules.filter(r=>r.status==='unverified').length,6);
assert.equal(db.rules.reduce((s,r)=>s+(r.history||[]).length,0),172);
assert(E.search(db,'',{history:true}).some(x=>x.r.id==='r0009'&&x.r.source.endsWith('.pdf')));
assert(E.search(db,'').every(x=>x.r.status==='official'));
assert(E.search(db,'',{review:true}).every(x=>x.r.status!=='official'));
const school=db.rules.find(r=>r.officialSeq===13);assert.equal(school.revised,'2026-12-02');assert.equal(school.effective,null);
assert(school.articles.find(a=>a.key==='제49조').text.includes('학·석사 연계과정'));
assert(school.pages.some(p=>p.text.includes('2027년 3월 1일')));
assert(!E.search(db,'창업벤처타운 기업 입주공간',{mode:'exact'}).some(x=>[284,385].includes(x.r.officialSeq)));
for(const r of db.rules.filter(r=>r.sourceKind==='official-html')) {
 assert(r.source.startsWith('https://rule.changwon.ac.kr/lmxsrv/law/lawFullContent.do?'));
 assert(r.articles.length);for(const a of r.articles){assert(a.anchor);assert(a.text.includes('조'));}
}
for(const seq of [342,386]){const r=db.rules.find(r=>r.officialSeq===seq);assert(r.pages.length>0);assert(r.pages.every(p=>p.text.length>10));}
const started=performance.now();assert(E.search(db,'교원 임용').length);console.log('Sync: sources, 172 preserved histories, current/review separation, new clauses and PDF pages passed; search ms',Math.round(performance.now()-started));
