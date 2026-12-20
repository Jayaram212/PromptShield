// In-process controller test. Supplies UI object doubles, no network or browser.
const fs=require("node:fs"), vm=require("node:vm"), assert=require("node:assert/strict");
const html=fs.readFileSync("dist/index.html","utf8");
class El {
  constructor(t){this.tagName=t;this.children=[];this.hidden=false;this.dataset={};this.style={};this.scrollLeft=this.scrollTop=this.selectionStart=this.selectionEnd=0;this.value='';this.classList={add(){},remove(){},toggle(){}}}
  append(...parts){for(const p of parts) if(p?.tagName==='fragment')this.append(...p.children);else this.children.push(p)}
  replaceChildren(...parts){this.children=[]; this.append(...parts)}
  replaceWith(...parts){this.replaceChildren(...parts)}
  set textContent(t){this.children=[String(t)]}
  get textContent(){return this.children.map(c=>typeof c==='string'?c:c.textContent||'').join('')}
  setAttribute(k,v){this[k]=v}
  removeAttribute(k){delete this[k]}
  addEventListener(k,f){this['on'+k]=f}
  remove(){} scrollIntoView(){} setSelectionRange(s,e){this.selectionStart=s;this.selectionEnd=e}
  focus(){}
  showModal(){this.open=true}close(){this.open=false}
  click(){if(!this.disabled)this.onclick?.({target:this})}
  getBoundingClientRect(){return {top:0,left:0,height:10}}
  querySelector(sel){const match=/\[data-(\w+)="(.*?)"\]/.exec(sel);return this.children.find(c=>c?.dataset?.[match[1]]===match[2]||c?.dataset?.[match[1]]===Number(match[2]))}
}
const els={},icons=[],nav=[], $=id=>els[id];
for (const m of html.matchAll(/<([a-z][a-z0-9]*)\b([^>]*)>/gi)){
 const t=m[1],s=m[2],el=new El(t);
 if(s.includes(" hidden"))el.hidden=true;
 if(/ id="(.*?)"/.test(s))els['#'+s.match(/ id="(.*?)"/)[1]]=el;
 for(const c of (s.match(/ class="(.*?)"/)?.[1]||'').split(' ')) if(c)els['.'+c]??=el;
 if(s.includes('data-icon=')){el.dataset.icon=s.match(/data-icon="(.*?)"/)[1];icons.push(el)}
 if(t==='a' && !s.includes('class=') && s.includes('href="#')){el.hash=s.match(/href="(.*?)"/)[1];nav.push(el)}
}
const nodes={body:new El('body'),
 createElement:t=>new El(t), createElementNS:(ns,t)=>new El(t),createTextNode:t=>t,createDocumentFragment:()=>new El('fragment'),
 querySelector:s=>{if(!$(s))throw new Error('Unknown selector '+s);return $(s)},
 querySelectorAll:s=>s==='nav a'?nav:s==='[data-icon]'?icons:[],documentElement:new El('html'),addEventListener(){}
};
let copied='', store={}, loc={protocol:'file:',hash:''};
const wnd={addEventListener(k,fn){this[k]=fn},scrollTo(){}};
const ctx=vm.createContext({document:nodes,window:wnd,clearTimeout(){},setTimeout(){},TextDecoder,TextEncoder,Blob,URL,location:loc,matchMedia:()=>({matches:false}),navigator:{clipboard:{writeText:x=>copied=x}},localStorage:{setItem(k,v){store[k]=v},getItem(k){return store[k]}}});
for(const file of ['icons','engine','policy','workbench','app'])vm.runInContext(fs.readFileSync('dist/'+file+'.js','utf8'),ctx);
const ok=m=>console.log('PASS',m);
const src=$('#source'), out=$('#output');
assert.equal($('#find-count').textContent,'4');
assert.equal($('#finding-groups').children.length,4);
assert(out.textContent.includes('ADMIN_EMAIL=[EMAIL_1]')&&out.textContent.includes('DB_PORT=5432'));ok('initial example');
$('#detail-toggle').click();assert(!$('#finding-list').hidden);$('#finding-groups').children[0].click();ok('drilldown');
for(const [i,b] of $('#example-list').children.entries()){b.click();assert(out.textContent);console.log(b.textContent,$('#find-count').textContent)}
$('#clear').click();assert.equal(src.value,'');assert.equal(out.textContent,'');assert($('#copy').disabled);ok('clear invalidates output');
src.value='API_KEY=exampleonly\nTENANT_ID=orbit-demo\nplain value';src.oninput();
assert($('#download').disabled);$('#scan').click();assert(!$('#copy').disabled);assert.equal(out.textContent,'API_KEY=[API_KEY_1]\nTENANT_ID=orbit-demo\nplain value');ok('input scan');
$('#copy').click();assert.equal(copied,out.textContent);ok('clipboard payload');
loc.hash='#rules'; wnd.hashchange();assert.equal($('#rules').hidden,false);
$('#field-name').value='TENANT_ID';$('#add-field').onsubmit({preventDefault(){}});assert($('#copy').disabled);
loc.hash='#scanner';wnd.hashchange();$('#scan').click();assert(out.textContent.includes('TENANT_ID=[CUSTOM_1]'));ok('add rule and rescan');
assert.equal($('#risk-text').textContent,'Input risk 90/100 · High');
$('#detail-toggle').click();
const review=$('#finding-list').children[0].children[1].children[0];
review.checked=true;review.onchange();
assert.equal($('#review-progress').textContent,'1 of 2 reviewed');
$('#pending-only').checked=true;$('#pending-only').onchange();
assert($('#finding-list').children[0].hidden);
$('#restore').click();$('#reply').value='here [CUSTOM_1] and [API_KEY_1]';$('#reveal').click();
assert.equal($('#restored').textContent,'here orbit-demo and exampleonly');
$('#restore-close').click();assert(!$('#restored').textContent);
$('#hide-source').click();assert($('.source').hidden);assert($('#file-status').hidden);assert($('#restore').disabled);
$('#hide-source').click();assert(!$('.source').hidden);
src.setSelectionRange(0,19);let blocked=false;src.oncopy({preventDefault(){blocked=true}});assert(blocked);
ok('risk, review, restore, screen-sharing and source-copy protection');
const off=src.value.indexOf('plain value');src.setSelectionRange(off,off+11);src.onselect();$('#mask-selection').click();
assert(out.textContent.includes('[SELECTION_1]'));ok('manual mask');
loc.hash='#activity';wnd.hashchange();assert.equal($('#stats').children[0].children[1].textContent,'3');
assert(!/exampleonly|orbit-demo|plain value/.test(JSON.stringify(store)));ok('activity counts, input not stored');
$('#clear-history').click();$('#dialog-actions').children.at(-1).click();assert.equal($('#stats').children[0].children[1].textContent,'0');ok('clear activity');
$('#theme').click();assert.equal(nodes.documentElement.dataset.theme,'dark');ok('theme');
$('#clear').click();
const data='api_key=demoonly\nDB_HOST=192.0.2.60';
$('#file').onchange({target:{files:[{size:data.length,name:"demo.txt",arrayBuffer:async()=>Buffer.from(data)}]}});
setImmediate(()=>{assert.equal(out.textContent,'api_key=[API_KEY_1]\nDB_HOST=[IP_ADDRESS_1]');ok('mock text file import')});
setImmediate(async()=>{
  const simulate=text=>({size:text.length,name:'company-secret.env',arrayBuffer:async()=>Buffer.from(text)});
  loc.hash='#batch';wnd.hashchange();
  $('#batch-input').onchange({target:{files:[simulate('api_key=sample1'),simulate('user=abc@example.com')]}});
  await new Promise(r=>setImmediate(r));
  assert.equal($('#batch-list').children.length,2);
  assert.equal($('#batch-preview').textContent,'api_key=[API_KEY_1]');
  assert($('#batch-save').disabled);$('#batch-check').checked=true;$('#batch-check').onchange();
  $('#batch-list').children[1].click();
  assert.equal($('#batch-preview').textContent,'user=[EMAIL_1]');
  $('#batch-check').checked=true;$('#batch-check').onchange();assert(!$('#batch-save').disabled);
  $('#batch-clear').click();assert($('#batch-save').disabled);assert(!$('#batch-preview').textContent);
  loc.hash='#activity';wnd.hashchange();
  assert.equal($('#stats').children[3].children[1].textContent,'3');
  $('#recording').checked=false;$('#recording').onchange();$('#scan').click();wnd.hashchange();
  assert.equal($('#stats').children[0].children[1].textContent,'3');
  assert(!/company-secret|sample1|abc@example|demoonly/.test(JSON.stringify(store)));
  ok('batch selection, review controls, counts, pause and private storage');
});
