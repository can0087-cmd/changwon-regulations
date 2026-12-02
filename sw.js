/* Increment RELEASE when changing app-shell files. Catalog uses network-first. */
const RELEASE = '2026-12-02-school-sync-1';
const PREFIX = 'cwnu-regulations-' + self.registration.scope;
const CACHE = PREFIX + RELEASE;
const ROOT = self.registration.scope;
const SHELL = ['index.html','style.css','app.js','engine.js','pwa.js','pwa.css',
  'manifest.webmanifest','sync-report.html','install.html','offline.html','icons/icon-192.png',
  'icons/icon-512.png','icons/maskable-512.png','icons/apple-touch-icon.png'];
const urlFor = path => new URL(path, ROOT).href;
const META = urlFor('__pwa_catalog_saved__');
async function broadcast(message) {
  for (const c of await self.clients.matchAll({type:'window',includeUncontrolled:true})) c.postMessage(message);
}
async function saveCatalog(cache, response) {
  await cache.put(urlFor('data/catalog.js'), response.clone());
  const savedAt = new Date().toISOString();
  await cache.put(META, new Response(JSON.stringify({savedAt}), {headers:{'Content-Type':'application/json'}}));
  await broadcast({type:'CATALOG_SAVED',savedAt});
}
self.addEventListener('install', event => event.waitUntil((async () => {
  const cache = await caches.open(CACHE);
  try {
    await cache.addAll([...SHELL,'data/catalog.js'].map(p=>new Request(urlFor(p),{cache:'reload'})));
    await cache.put(META,new Response(JSON.stringify({savedAt:new Date().toISOString()})));
  } catch (error) { await caches.delete(CACHE); throw error; }
  // Keep a new worker waiting until the user chooses to apply the update.
})()));
self.addEventListener('activate', event => event.waitUntil((async () => {
  for (const key of await caches.keys()) if (key.startsWith(PREFIX) && key !== CACHE) await caches.delete(key);
  await self.clients.claim();
})()));
self.addEventListener('message', event => {
  if (event.data?.type === 'APPLY_UPDATE') self.skipWaiting();
  if (event.data?.type === 'CACHE_STATUS') event.waitUntil((async()=>{
    const cache=await caches.open(CACHE), response=await cache.match(META);
    event.source?.postMessage({type:'CACHE_STATUS',ready:!!(await cache.match(urlFor('data/catalog.js'))),...(response?await response.json():{})});
  })());
});
async function catalogResponse(request) {
  const cache=await caches.open(CACHE), controller=new AbortController();
  const timeout=setTimeout(()=>controller.abort(),8000);
  try {
    const response=await fetch(request,{cache:'no-cache',signal:controller.signal});
    if (!response.ok || /text\/html/i.test(response.headers.get('Content-Type')||'')) throw new Error('Catalog unavailable');
    await saveCatalog(cache,response); return response;
  } catch (error) {
    const cached=await cache.match(urlFor('data/catalog.js'));
    if(cached) {await broadcast({type:'OFFLINE_CATALOG'});return cached;}
    return new Response('/* 검색 데이터가 없습니다. 인터넷 연결 후 다시 여세요. */',{status:503,headers:{'Content-Type':'application/javascript'}});
  } finally {clearTimeout(timeout);}
}
self.addEventListener('fetch', event => {
  const request=event.request, url=new URL(request.url);
  if(request.method!=='GET'||url.origin!==new URL(ROOT).origin||!url.href.startsWith(ROOT))return;
  const relative=url.pathname.slice(new URL(ROOT).pathname.length);
  // Never store administrator pages, approval requests, PDFs or third-party laws.
  if(relative==='data/catalog.js') {event.respondWith(catalogResponse(request));return;}
  const file=relative===''?'index.html':relative;
  if(SHELL.includes(file)) {
    event.respondWith((async()=>{
      const cache=await caches.open(CACHE), cached=await cache.match(urlFor(file));
      return cached || fetch(request);
    })());
  } else if(request.mode==='navigate' && !relative.startsWith('api/') && !relative.startsWith('admin')) {
    event.respondWith(fetch(request).catch(async()=> (await caches.open(CACHE)).match(urlFor('offline.html'))));
  }
});
