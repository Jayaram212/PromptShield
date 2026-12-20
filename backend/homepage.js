(() => {
  'use strict';
  const $=id=>document.getElementById(id);
  const toggle=$('menu-toggle'),menu=$('menu');
  toggle.hidden=false;
  function showMenu(open){menu.classList.toggle('open',open);toggle.setAttribute('aria-expanded',String(open));}
  toggle.onclick=()=>showMenu(toggle.getAttribute('aria-expanded')!=='true');
  menu.onclick=()=>showMenu(false);
  document.addEventListener('keydown',e=>{if(e.key==='Escape'){showMenu(false);}});
  function openResource(){
    const el=$(location.hash.slice(1));
    if(el?.tagName==='DETAILS'){el.open=true;el.scrollIntoView({block:'start'});}
  }
  openResource();window.addEventListener('hashchange',openResource);
  const samples=[
    'APP_ENV=production\nADMIN_EMAIL=alex@example.org\n\nDB_HOST=192.0.2.42\nDB_PORT=5432\nDB_PASSWORD="demo_only"\n\nAPI_KEY=sample_value',
    '# Example Python client\napi_key = "demo_only"\nuser = "alex@example.org"\nhost = "192.0.2.8"\n\ntimeout = 5\nheaders = {\n  "Authorization": "Bearer demo_123"\n}',
    'INFO   checkout started\nuser: alex@example.org\nref: CUST-0421\nhost: 192.0.2.42\n\nHTTP 502 on /checkout\nretry: 1\nstatus: waiting'
  ];
  const tabs=[...document.querySelectorAll('[data-sample]')],source=$('demo-input'),output=$('demo-output'),copy=$('copy-sample'),status=$('demo-status');
  let index=0,masked=true,scan=null,values=[...samples],timer;
  if(!globalThis.PromptShield){$('hint').textContent='The live scanner could not load. Refresh to try again.';return;}
  function repaint(){
    clearTimeout(timer);scan=null;
    output.replaceChildren();copy.disabled=true;
    try{
      const text=source.value;
      if(text.length>10000)throw Error('Use a shorter sample.');
      scan=PromptShield.scan(text);
      let previous=0;
      for(const hit of scan.hits){
        output.append(document.createTextNode(scan.masked.slice(previous,hit.outStart)));
        const mark=document.createElement('mark');mark.textContent=hit.label;output.append(mark);
        previous=hit.outEnd;
      }
      output.append(document.createTextNode(scan.masked.slice(previous)));
      copy.disabled=!text.trim();
      const n=scan.hits.length;
      status.querySelector('span').textContent=n+' '+(n===1?'value':'values')+(masked?' masked':' found');
      status.classList.toggle('caution',!!scan.warnings.length);
      $('hint').textContent=scan.warnings.length?'Possible prompt injection. Check the text.':text===samples[index]?'Select Original to edit a fictional sample.':'Review the masked output before sharing.';
      $('demo-lines').textContent=text.split('\n').map((_,i)=>i+1).join('\n');
    }catch{
      scan=null;status.querySelector('span').textContent='Scan paused';
      $('hint').textContent='Use a shorter plain-text sample.';
    }
    $('demo-lines').scrollTop=(masked?output:source).scrollTop;
  }
  function mode(next){
    masked=next;source.hidden=next;output.hidden=!next;
    $('original').setAttribute('aria-pressed',String(!next));$('masked').setAttribute('aria-pressed',String(next));
    repaint();
  }
  function choose(n){
    index=n;source.value=values[index];source.scrollTop=output.scrollTop=0;
    tabs.forEach((el,i)=>el.setAttribute('aria-pressed',String(i===index)));mode(true);
  }
  tabs.forEach((el,i)=>el.onclick=()=>choose(i));
  source.oninput=()=>{values[index]=source.value;repaint();};
  for(const el of [source,output])el.onscroll=()=>{$('demo-lines').scrollTop=el.scrollTop;};
  source.addEventListener('copy',e=>{if(!scan||scan.hits.some(h=>h.start<source.selectionEnd&&h.end>source.selectionStart)){
    e.preventDefault();$('hint').textContent='Use Copy masked sample for detected values.';
  }});
  $('try').onclick=e=>{e.preventDefault();mode(false);source.focus();source.select();$('example').scrollIntoView({block:'nearest'});};
  $('original').onclick=()=>{mode(false);source.focus();};
  $('masked').onclick=()=>mode(true);
  $('reset-demo').hidden=copy.hidden=false;
  $('reset-demo').onclick=()=>{values=[...samples];choose(0);};
  copy.onclick=async()=>{
    if(!scan||copy.disabled)return;
    mode(true);const current=scan;
    try{
      await navigator.clipboard.writeText(current.masked);
      if(current!==scan)return;
      $('hint').textContent='Masked sample copied.';timer=setTimeout(repaint,2100);
    }catch{
      if(current!==scan)return;
      const sel=getSelection(),range=document.createRange();
      range.selectNodeContents(output);sel.removeAllRanges();sel.addRange(range);
      $('hint').textContent='Press Ctrl or Command + C to copy.';
    }
  };
  window.addEventListener('pagehide',()=>{values=[...samples];choose(0);});
  choose(0);
})();
