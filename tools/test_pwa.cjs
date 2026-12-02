const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const root=path.resolve(__dirname,'..'),manifest=JSON.parse(fs.readFileSync(path.join(root,'manifest.webmanifest'),'utf8'));
assert.equal(manifest.start_url,'./index.html');assert.equal(manifest.scope,'./');assert.equal(manifest.display,'standalone');
for(const icon of [...manifest.icons,{src:'icons/apple-touch-icon.png',sizes:'180x180'}]){const b=fs.readFileSync(path.join(root,icon.src));assert.equal(b.subarray(1,4).toString(),'PNG');assert.equal(b.readUInt32BE(16),Number(icon.sizes.split('x')[0]));}
function harness({failInstall=false}={}) {
 const handlers={},stores=new Map(),messages=[];let network=true,fetches=0;
 const scope='https://example.github.io/changwon-regulations/';
 const key=q=>typeof q==='string'?q:q.url;
 const caches={async open(name){if(!stores.has(name))stores.set(name,new Map());const m=stores.get(name);return {async put(k,v){m.set(key(k),v.clone())},async match(k){return m.get(key(k))?.clone()},async addAll(reqs){if(failInstall)throw Error('404');for(const req of reqs){assert(fs.existsSync(path.join(root,new URL(req.url).pathname.split('/changwon-regulations/')[1])));m.set(req.url,new Response('cached '+req.url))}}}},async keys(){return [...stores.keys()]},async delete(n){return stores.delete(n)}};
 const ctx={URL,Request,Response,AbortController,setTimeout,clearTimeout,caches,console,self:{registration:{scope},clients:{async matchAll(){return [{postMessage:m=>messages.push(m)}]},async claim(){}},addEventListener:(n,f)=>handlers[n]=f,skipWaiting:()=>{}},fetch:async()=>{fetches++;if(!network)throw Error('offline');return new Response('window.CATALOG={schema:1}',{headers:{'Content-Type':'application/javascript'}})}};
 vm.runInNewContext(fs.readFileSync(path.join(root,'sw.js'),'utf8'),ctx);
 return {handlers,stores,messages,offline:()=>network=false,async lifecycle(name){let wait;handlers[name]({waitUntil:p=>wait=p});await wait},async request(relative,{method='GET',mode='cors',external=false}={}){let answer;handlers.fetch({request:{url:external?relative:new URL(relative,scope).href,method,mode},respondWith:p=>answer=p});return answer?await answer:undefined}};
}
(async()=>{
 const h=harness();await h.lifecycle('install');await h.lifecycle('activate');
 assert.equal(h.stores.size,1);assert(await h.request('index.html'));
 const online=await h.request('data/catalog.js');assert((await online.text()).includes('window.CATALOG'));
 h.offline();assert.equal(await (await h.request('data/catalog.js')).text(),'window.CATALOG={schema:1}');assert(h.messages.some(x=>x.type==='OFFLINE_CATALOG'));
 assert.equal(await h.request('admin.html',{mode:'navigate'}),undefined);
 assert.equal(await h.request('api/approve',{method:'POST'}),undefined);
 assert.equal(await h.request('https://www.law.go.kr/법령/고등교육법',{external:true}),undefined);
 assert((await (await h.request('sources/sample.pdf',{mode:'navigate'})).text()).includes('offline.html'));
 const failed=harness({failInstall:true});await assert.rejects(()=>failed.lifecycle('install'));assert.equal(failed.stores.size,0);
 console.log('PWA manifest/icons, nested path, offline fallback, excluded admin/external requests, failed-install cleanup: passed');
})().catch(e=>{console.error(e);process.exitCode=1});

