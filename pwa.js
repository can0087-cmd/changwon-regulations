(() => {
  // The source PDFs have not been approved for public upload.
  if(location.hostname==='can0087-cmd.github.io') {
    const list=document.querySelector('#list');
    const markPending=()=>list?.querySelectorAll('a[href^="sources/"]').forEach(a=>{
      const notice=document.createElement('span');notice.className='pwa-note';
      notice.textContent=a.textContent+' · PDF 공개 준비 중';a.replaceWith(notice);
    });
    if(list){markPending();new MutationObserver(markPending).observe(list,{childList:true,subtree:true});}
  }
  const button=document.querySelector('#install-app'), status=document.querySelector('#pwa-status');
  const update=document.querySelector('#apply-update');
  let prompt=null,registration=null,ready=false,savedAt='',fallback=false,reloading=false;
  const standalone=()=>matchMedia('(display-mode: standalone)').matches||navigator.standalone===true;
  const render=()=>{
    if(button)button.hidden=standalone();
    const date=savedAt?new Date(savedAt).toLocaleString('ko-KR',{timeZone:'Asia/Seoul'}):'';
    if(status)status.textContent=(navigator.onLine&&!fallback?'온라인':'저장본 사용 중 · 현행 여부는 연결 후 확인')+
      (ready?' · 오프라인 검색 준비됨':' · 오프라인 검색 준비 중')+(date?' · 검색 자료 저장 '+date:'');
  };
  window.addEventListener('beforeinstallprompt',e=>{e.preventDefault();prompt=e;if(button){button.hidden=false;button.textContent='앱 설치';}});
  window.addEventListener('appinstalled',()=>{prompt=null;render();});
  if(button)button.onclick=async()=>{
    if(!prompt){location.href='install.html';return;}
    const pending=prompt;prompt=null;
    try{await pending.prompt();await pending.userChoice;}catch(_){location.href='install.html';}
    render();
  };
  window.addEventListener('offline',render);
  window.addEventListener('online',()=>{fallback=false;render();});
  render();
  if(location.protocol==='file:'){
    if(status)status.textContent='파일 실행 모드 · 홈 화면 설치와 오프라인 저장은 HTTPS 사이트에서 사용할 수 있습니다.';
    return;
  }
  if(!('serviceWorker' in navigator)||!window.isSecureContext){
    if(status)status.textContent='이 환경에서는 설치·오프라인 저장을 지원하지 않습니다. HTTPS 주소를 Chrome·Edge·Safari에서 여세요.';return;
  }
  navigator.serviceWorker.addEventListener('message',e=>{
    if(e.data?.type==='CATALOG_SAVED'){ready=true;savedAt=e.data.savedAt;fallback=false;}
    if(e.data?.type==='CACHE_STATUS'){ready=e.data.ready;savedAt=e.data.savedAt||savedAt;}
    if(e.data?.type==='OFFLINE_CATALOG')fallback=true;
    render();
  });
  navigator.serviceWorker.addEventListener('controllerchange',()=>{
    if(reloading){location.reload();return;}
    navigator.serviceWorker.controller?.postMessage({type:'CACHE_STATUS'});
  });
  const offerUpdate=()=>{if(update&&registration?.waiting)update.hidden=false;};
  if(update)update.onclick=()=>{if(registration?.waiting){reloading=true;update.disabled=true;registration.waiting.postMessage({type:'APPLY_UPDATE'});}};
  navigator.serviceWorker.register('sw.js',{scope:'./',updateViaCache:'none'}).then(async reg=>{
    registration=reg;offerUpdate();
    reg.addEventListener('updatefound',()=>{
      const worker=reg.installing;worker?.addEventListener('statechange',()=>{if(worker.state==='installed')offerUpdate();});
    });
    const active=await navigator.serviceWorker.ready;
    active.active?.postMessage({type:'CACHE_STATUS'});
    document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible'&&navigator.onLine)reg.update().catch(()=>{});});
  }).catch(()=>{if(status)status.textContent='오프라인 저장에 실패했습니다. 인터넷 연결과 기기 여유 공간을 확인한 후 다시 여세요.';});
})();

