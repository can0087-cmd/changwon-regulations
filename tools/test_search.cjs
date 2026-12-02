const assert=require('node:assert/strict');const fs=require('node:fs');const path=require('node:path');
const root=path.resolve(__dirname,'..');const db=JSON.parse(fs.readFileSync(path.join(root,'data/catalog.json'),'utf8'));const E=require('../engine.js');
assert.equal(db.rules.length,172);assert.equal(db.pageCount,968);
let rows=E.search(db,'겸임교원 자격');assert.equal(rows[0].r.id,'r0248');assert.equal(rows[0].a.key,'제3조');
rows=E.search(db,'',{rule:'r0009',article:'제7조'});assert.equal(rows.length,1);assert.equal(rows[0].a.page,10);assert.equal(rows[0].a.page-rows[0].r.offset,2);assert(rows[0].a.text.includes('고등교육법'));
assert(E.search(db,'위임전결').some(x=>x.r.id==='r0317'));
assert(E.search(db,'스마트팩토리',{rule:'r0742'}).length);
assert(E.search(db,'',{history:true}).length===0);
assert.equal(E.search(db,'zzxxyy없는단어').length,0);
assert(E.search(db,'별표',{rule:'r0317'}).some(x=>x.a.kind==='page'));
assert.equal(E.citations('「고등교육법」 제14조')[0].article,'제14조');
for(const r of db.rules){assert(fs.existsSync(path.join(root,r.source)));for(const a of r.articles){assert(a.page>=r.start&&a.endPage<=r.end);assert(a.page<=a.endPage)}}
const t=performance.now();E.search(db,'휴일에 출장에서 복귀하면 교통비를 받을 수 있나요?');console.log('Search and source tests passed; query ms:',Math.round(performance.now()-t));

