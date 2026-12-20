(() => {
  'use strict';
  const $ = selector => document.querySelector(selector);
  const {types, keyName, scan, validate} = PromptShield;
  const make = (tag, cls, content) => {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (content !== undefined) el.textContent = content;
    return el;
  };
  function icon(name, extra = '') {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('fill', 'none');
    svg.setAttribute('stroke', 'currentColor');
    svg.setAttribute('stroke-width', '1.9');
    svg.setAttribute('stroke-linecap', 'round');
    svg.setAttribute('stroke-linejoin', 'round');
    svg.setAttribute('class', 'ico ' + extra);
    svg.setAttribute('aria-hidden', 'true');
    // Only local constant SVG shapes are used here. Source and file names always use text nodes.
    svg.innerHTML = glyphs[name];
    return svg;
  }
  function tile(kind) {
    const el = make('span','tile');
    el.dataset.kind = kind;
    el.append(icon(types[kind][1]));
    return el;
  }
  document.querySelectorAll('[data-icon]').forEach(el => el.replaceWith(icon(el.dataset.icon)));
  const setText = (el, name, text) => el.replaceChildren(icon(name), document.createTextNode(text));
  const title = (el, label) => { el.title = label; el.setAttribute('aria-label', label); };
  // Hosted profiles have independent storage on this device. The offline app
  // and the extension keep their original keys. No source text is persisted.
  const profile = document.documentElement.dataset.psAccount;
  const prefix = profile ? 'ps.v1.' + profile + '.' : 'ps.v1.';
  function read(key, fallback) {
    try { return JSON.parse(localStorage.getItem(prefix + key)) ?? fallback; }
    catch { return fallback; }
  }
  let toastTimer;
  function notify(message) {
    $('#toast').textContent = message;
    $('#toast').hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { $('#toast').hidden = true; }, 3300);
  }
  function save(key, value) {
    try { localStorage.setItem(prefix + key, JSON.stringify(value)); return true; }
    catch { notify('Local storage is unavailable. Changes last for this tab only.'); return false; }
  }
  function theme(dark) {
    document.documentElement.dataset.theme = dark ? 'dark' : 'light';
    $('#theme').replaceChildren(icon(dark ? 'Sun' : 'Moon'));
    title($('#theme'), 'Switch to ' + (dark ? 'light' : 'dark') + ' mode');
  }
  theme(read('dark',false));
  $('#theme').onclick = () => {
    const flag = document.documentElement.dataset.theme !== 'dark';
    theme(flag); save('dark',flag);
  };
  const dialog = $('#modal');
  function modal(heading, description, confirmText, action) {
    $('#dialog-title').textContent = heading;
    // These templates contain only fixed help text defined in this file.
    $('#dialog-body').innerHTML = description;
    const buttons = $('#dialog-actions');
    buttons.replaceChildren();
    if (action) {
      const cancel = make('button', 'btn light', 'Cancel');
      cancel.onclick = () => dialog.close();
      buttons.append(cancel);
    }
    const ok = make('button', 'btn primary', confirmText || 'Got it');
    ok.onclick = () => { dialog.close(); action?.(); };
    buttons.append(ok);
    dialog.showModal();
  }
  $('#close').onclick = () => dialog.close();
  $('#privacy').onclick = () => modal('What stays on this device',
    '<p>PromptShield scans in this tab. It does not upload your code, call AI services or send telemetry.</p>' +
    '<p>Source and previews stay in tab memory. The browser stores your preferences, custom field names and up to seven days of activity counts. You can pause or clear counts under Overview.</p>' +
    '<p>Copied text can remain in clipboard history. Downloaded files stay on your device. Review the result and follow your organization’s sharing policy.</p>');
  $('#help').onclick = () => modal('How to scan code',
    '<ol><li>Paste code, drop a UTF-8 text file on the editor or choose an example.</li>' +
    '<li>Live scan runs after you stop typing. Choose <b>Scan code</b> or press Ctrl / ⌘ + Enter to record a scan. Pink marks show matches. Green marks are replacements.</li>' +
    '<li>Select missed text in the source and choose <b>Mask selection</b>. Editing the source resets manual masks.</li>' +
    '<li>Review the result, then copy it or download a text file. The preview is for discussion, not execution.</li></ol>' +
    '<p>Scans use patterns. Names, encoded or split credentials and unexpected formats can be missed. Stay within 100,000 characters, 4,000 lines and 1,500 findings.</p>');
  const extension = location.protocol === 'chrome-extension:';
  title($('#open-extension'), extension ? 'About the installed extension' : 'Get the Chrome extension');
  if (extension) $('#open-extension span').textContent = 'Extension active';
  $('#open-extension').onclick = () => {
    if (extension) return modal('PromptShield for Chrome','<p>This copy runs offline in an extension tab. It has no site access and cannot read other tabs. Use the toolbar icon to open the scanner.</p>');
    modal('Chrome extension',
      '<p>Open PromptShield offline from the Chrome toolbar. The extension has no access to your browsing history or other sites.</p>' +
      '<ol><li>Download and unzip the package on your computer.</li><li>Open <code>chrome://extensions</code> and turn on Developer mode.</li>' +
      '<li>Choose <b>Load unpacked</b> and select the folder containing <code>manifest.json</code>.</li><li>Open the extension and paste your code into its scanner.</li></ol>' +
      '<p>This is a development build. Use it only where your device policy allows unpacked extensions.</p>',
      'Download ZIP', () => download('promptshield-extension.zip','promptshield-extension.zip'));
  };
  function download(url, name) {
    const a = make('a'); a.download = name; a.href = url;
    document.body.append(a); a.click(); a.remove();
  }
  const examples = [
    ['.env', 'FileCode2', [
      '# Application settings',
      'APP_NAME=Orbit',
      'APP_ENV=production',
      'ADMIN_EMAIL=alex@example.com',
      '',
      '# Database connection',
      'DB_HOST=10.24.8.12',
      'DB_PORT=5432',
      'DB_PASSWORD="demo_pass_42!"',
      '',
      '# Payments',
      'STRIPE_API_KEY=sk_test_demo_7Qm2K9'
    ]],
    ['client.py', 'CodeXml', [
      '# Example API client','import requests','',
      'api_key = "demo_key_2450"','headers = {','    "Authorization": "Bearer demo_only",','}',
      'response = requests.get(','    "https://api.example.org",','    headers=headers,','    timeout=5,',')'
    ]],
    ['settings.json', 'FileJson', [
      '{','  "app": "Orbit",','  "database": {','    "host": "192.0.2.42",','    "password": "demo_only"','  },',
      '  "apiKey": "sample_value",','  "owner": "alex@example.com",','  "customer": "CUST-1824"','}'
    ]],
    ['service.js', 'Braces', [
      '// Development configuration','const config = {','  app: "Orbit",','  apiKey: "example_only",',
      '  accessToken: "demo_value",','  host: "192.0.2.18",','  email: "dev@example.com",','};','',
      'export default config;'
    ]],
    ['support.log', 'FileText', [
      'HTTP 502 on /checkout','Customer: CUST-0421','Email: alex@example.org','Phone: +1 202 555 0148',
      'Authorization: Bearer demo_only','Upstream: 192.0.2.42','Retry for alex@example.org failed.'
    ]]
  ];

  const source = $('#source'), output = $('#output'), paint = $('#paint');
  const list = $('#finding-list'), groups = $('#finding-groups');
  const inputGutter = $('#source-numbers'), resultGutter = $('#out-numbers');
  const validPolicy = Array.isArray(globalThis.PROMPTSHIELD_FIELDS) &&
    globalThis.PROMPTSHIELD_FIELDS.length <= 50 &&
    globalThis.PROMPTSHIELD_FIELDS.every(n => typeof n === 'string' && keyName.test(n));
  const defaults = validPolicy ? globalThis.PROMPTSHIELD_FIELDS : [];
  const stored = read('fields',[]);
  let fields = Array.isArray(stored) ? stored.filter(n => typeof n === 'string' && keyName.test(n)).slice(0,50) : [];
  let result = null, literals = [], example = false, name = '', dirty = false, selected = -1, readId = 0;
  let copyTimer, statusTimer;
  // Checkmarks and replies never leave this document.
  let reviewed=new Set(), liveTimer, concealed=false;
  const replyDialog=$('#restore-dialog');
  function discardReply(){
    $('#reply').value=''; $('#restored').textContent=''; $('#restored').hidden=true;
    $('#restored-status').textContent='';
  }
  replyDialog.onclose=discardReply;
  $('#restore-close').onclick=()=>{discardReply();replyDialog.close();};
  $('#restore').onclick=()=>{
    if(!result?.hits.length||concealed)return;
    discardReply();replyDialog.showModal();$('#reply').focus();
  };
  $('#reply').oninput=()=>{$('#restored').hidden=true;$('#restored').textContent='';$('#restored-status').textContent='';};
  $('#reveal').onclick=()=>{
    if(!result||concealed)return;
    const reply=$('#reply').value;
    try {
      const filled=PromptShield.restore(reply,source.value,result);
      $('#restored').textContent=filled;$('#restored').hidden=filled===reply;
      $('#restored-status').textContent=filled===reply?'No matching placeholders from this scan.':'Sensitive values are visible. Close this window to discard the reply.';
    } catch(e){$('#restored').textContent='';$('#restored').hidden=true;$('#restored-status').textContent=e.message;}
  };
  function saveBlob(blob,fileName){
    const url=URL.createObjectURL(blob);download(url,fileName);setTimeout(()=>URL.revokeObjectURL(url),30000);
  }
  function saveReport(payload,fileName){
    saveBlob(new Blob([JSON.stringify(payload,null,2)],{type:'application/json'}),fileName);
  }
  $('#export-report').onclick=()=>{
    if(result)saveReport(PromptShieldTools.report(result,reviewed),'promptshield-review.json');
  };
  $('#risk').onclick=()=>modal('How the score works',
    '<p>This score describes the original input. It cannot certify the masked copy.</p><p>Start with the highest weight. Private keys score 95, credentials 85, cards 80, possible secrets and suspicious instructions 65, custom fields 60, manual masks 50, addresses 45, phones and customer IDs 40, email 35 and IP addresses 20.</p><p>Add 5 points for each extra match or warning, up to 15 extra points and 100 total. Moderate starts at 40 and high starts at 80. Check every flagged line.</p>');
  function updateMeter(){
    const count=result?.hits.length||0;
    $('#review-progress').textContent=count?reviewed.size+' of '+count+' reviewed':'';
    const r=result?.risk;
    $('#risk-text').textContent=r?'Input risk '+r.score+'/100 · '+r.level:'Waiting for scan';
    $('#risk').dataset.level=r?.level||'';
    const warning=$('#instruction-alert');
    const flags=result?.warnings||[];
    warning.hidden=!flags.length;
    warning.textContent=flags.length?'Possible prompt injection. Review '+flags.slice(0,4).map(w=>'line '+w.line+' ('+w.kind+')').join(', ')+(flags.length>4?' and '+(flags.length-4)+' more':'')+'. These instructions remain in the text. Remove them if they are untrusted.':'';
    $('#restore').disabled=concealed||!count;
    $('#export-report').disabled=!result;
    $('#hide-source').disabled=!result&&!concealed;
  }
  function showSource(hide){
    concealed=hide;
    $('.source').hidden=hide;
    $('.work').classList.toggle('concealed',hide);
    $('#file-status').hidden=hide;
    $('#hide-source').setAttribute('aria-pressed',String(hide));
    setText($('#hide-source'),hide?'Eye':'EyeOff',hide?'Show source':'Hide source');
    if(hide){
      discardReply();if(replyDialog.open)replyDialog.close();
      source.setSelectionRange(0,0);
      $('#mask-selection').hidden=true;$('#file-status').replaceChildren();
      notify('Source hidden. Inspect the masked output for missed secrets.');
    } else {renderText();selectionState();}
    updateMeter();
  }
  $('#hide-source').onclick=()=>{if(concealed||result)showSource(!concealed);};
  $('#live').checked=read('live',true)!==false;
  $('#live').onchange=()=>{
    clearTimeout(liveTimer);save('live',$('#live').checked);
    if($('#live').checked && !result && source.value.trim())run(false);
  };
  // A native copy from the raw editor gets a warning. This tab never reads the clipboard.
  source.addEventListener('copy',event=>{
    const a=source.selectionStart,b=source.selectionEnd;
    if(a===b)return;
    if(!result||result.hits.some(h=>h.start<b&&h.end>a)){
      event.preventDefault();notify('Copy stopped. Scan and use Copy output, or select text without matches.');
    }
  });
  function filterList(){
    let visible=0;
    const kind=$('#type-filter').value, pending=$('#pending-only').checked;
    Array.from(list.children).forEach((row,i)=>{
      row.hidden=!!((kind && kind!==result?.hits[i]?.type)||(pending&&reviewed.has(i)));
      if(!row.hidden)visible++;
    });
    $('#filter-total').textContent=visible?visible+' shown':'No matching findings';
  }
  $('#type-filter').onchange=filterList;
  $('#pending-only').onchange=filterList;
  function reviewRows(){
    const dropdown=$('#type-filter');
    dropdown.replaceChildren(make('option','','All types'));
    dropdown.children[0].value='';
    for(const kind of Object.keys(result.counts)){
      const opt=make('option','',types[kind][0]);opt.value=kind;dropdown.append(opt);
    }
    dropdown.value='';$('#pending-only').checked=false;
    result.hits.forEach((hit,i)=>{
      const row=make('div','review-line'), btn=make('button','detailrow'), box=make('input');
      const label=make('label','check-label');box.type='checkbox';box.checked=reviewed.has(i);
      box.setAttribute('aria-label','Reviewed '+types[hit.type][0]+' on line '+hit.line+', match '+(i+1));
      label.append(box,document.createTextNode('Reviewed'));
      box.onchange=()=>{
        if(box.checked)reviewed.add(i);else reviewed.delete(i);
        row.classList.toggle('done',box.checked);updateMeter();filterList();
        if(row.hidden)$('#pending-only').focus();
      };
      btn.append(tile(hit.type),make('b','',types[hit.type][0]),make('small','','Line '+hit.line),make('span','hit-tag',hit.label));
      btn.onclick=()=>focusHit(i);
      row.append(btn,label);list.append(row);
    });
    filterList();
  }

  function syncSource() {
    paint.style.transform = 'translate(' + -source.scrollLeft + 'px,' + -source.scrollTop + 'px)';
    inputGutter.style.transform = 'translateY(' + -source.scrollTop + 'px)';
  }
  function syncOutput() { resultGutter.style.transform = 'translateY(' + -output.scrollTop + 'px)'; }
  source.onscroll = syncSource;
  output.onscroll = syncOutput;
  const lineNumbers = n => Array.from({length:n}, (_,i) => i+1).join('\n');
  function plain(fragment, value) {
    // Apply subtle syntax color without interpreting user input as markup.
    const tokens = /^(?:[ \t]*(?:#|\/\/).*$|[ \t]*[A-Za-z_][A-Za-z0-9_.-]*(?=[ \t]*=))/gm;
    let pos = 0;
    for (const hit of value.matchAll(tokens)) {
      fragment.append(value.slice(pos, hit.index));
      fragment.append(make('span',/^\s*(?:#|\/\/)/.test(hit[0]) ? 'comment' : 'var',hit[0]));
      pos = hit.index + hit[0].length;
    }
    fragment.append(value.slice(pos));
  }
  function draw(target, value, masked) {
    const content = document.createDocumentFragment();
    let pos = 0;
    for (const [i,h] of (result?.hits || []).entries()) {
      const a = masked ? h.outStart : h.start, b = masked ? h.outEnd : h.end;
      plain(content, value.slice(pos,a));
      const mark = make('mark', '', value.slice(a,b));
      mark.dataset.match = i;
      content.append(mark);
      pos = b;
    }
    plain(content, value.slice(pos));
    target.replaceChildren(content);
  }
  function renderText() {
    const n = source.value.split('\n').length;
    inputGutter.textContent = lineNumbers(Math.min(n,4000));
    if (source.value.length > PromptShield.LIMIT || n > PromptShield.MAX_LINES) {
      paint.textContent = source.value;
    } else draw(paint,source.value,false);
    if(!concealed)$('#file-status').replaceChildren(icon('FileCode2'), document.createTextNode(
      (name ? (example ? 'Example ' : '') + name + '  ·  ' : '') + n.toLocaleString() +
      (n === 1 ? ' line' : ' lines') + '  ·  ' + source.value.length.toLocaleString() + ' characters'));
    syncSource();
  }
  function showError(message = '') {
    $('#message').textContent = message;
    $('#message').hidden = !message;
  }
  function resetCopy() {
    clearTimeout(copyTimer);
    setText($('#copy'),'Copy','Copy output');
  }
  function refresh() {
    reviewed.clear();discardReply();if(replyDialog.open)replyDialog.close();
    resetCopy();
    selected = -1;
    const ready = !!result, n = result?.hits.length || 0;
    renderText();
    $('#download').disabled = $('#copy').disabled = !ready;
    $('#scan').disabled = !source.value.trim();
    $('#clear').disabled = !source.value;
    const badge = $('#result-status');
    badge.classList.toggle('off', !ready || !n);
    setText(badge, ready && n ? 'CircleCheck' : 'Info', ready ? (n ? n + ' masked' : 'No matches') : 'Unscanned');
    output.hidden = !ready;
    $('.blank').hidden = ready;
    if (ready) {
      draw(output,result.masked,true);
      resultGutter.textContent = lineNumbers(result.masked.split('\n').length);
    } else {
      output.replaceChildren(); resultGutter.textContent = '';
    }
    output.scrollTop = output.scrollLeft = 0;
    syncOutput();
    updateMeter();renderFindings();
    selectionState();
  }
  function invalidate(edited = false) {
    if(!edited)resetBatch();
    clearTimeout(liveTimer);readId++;
    clearTimeout(statusTimer);
    setText($('#scan'),'ScanLine','Scan code');
    if (edited) { dirty = !!source.value; name = ''; example = false; literals = []; }
    result = null; showError(); refresh();
    try { validate(source.value); } catch (e) { showError(e.message); $('#scan').disabled = true; }
  }
  function run(count = true) {
    clearTimeout(liveTimer);
    showError();
    if (!source.value.trim()) return invalidate();
    try {
      if (!validPolicy) throw Error('Masking rules did not load. Reload this page before scanning.');
      result = scan(source.value,{fields:[...new Set([...defaults,...fields])],literals});
    } catch (e) {
      result = null; refresh(); showError(e.message); return;
    }
    refresh();
    if (count) {
      record(result);
      clearTimeout(statusTimer);
      setText($('#scan'),'Check','Scanned');
      statusTimer = setTimeout(() => setText($('#scan'),'ScanLine','Scan code'), 1400);
      if (matchMedia('(max-width:760px)').matches) $('.result').scrollIntoView({block:'nearest'});
    }
  }
  function loadText(text, fileName = '', sample = false) {
    clearTimeout(liveTimer);readId++;
    clearTimeout(statusTimer);
    setText($('#scan'),'ScanLine','Scan code');
    source.value = text;
    name = fileName; example = sample; dirty = !!text && !sample; literals = [];
    source.scrollTop = source.scrollLeft = 0;
    source.setSelectionRange(0,0);
    list.hidden = true;
    run(false);
  }
  function replaceCurrent(action) {
    if (dirty && source.value) modal('Replace current code?', '<p>This will clear the current source, manual masks and output from the editor. The original file on disk will stay unchanged.</p>', 'Replace', action);
    else action();
  }
  source.oninput = () => {
    invalidate(true);
    if($('#live').checked && !$('#scan').disabled)liveTimer=setTimeout(()=>run(false),260);
  };
  source.onkeydown = e => {
    if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); run(); }
  };
  $('#scan').onclick = () => run();
  $('#clear').onclick = () => { loadText(''); source.focus(); };
  const menu = $('#example-list');
  function toggleMenu(open) {
    menu.hidden = !open;
    $('#examples').setAttribute('aria-expanded',String(open));
  }
  $('#examples').onclick = () => toggleMenu(menu.hidden);
  document.addEventListener('click', e => { if (!e.target.closest('.example-wrap')) toggleMenu(false); });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && !menu.hidden) { toggleMenu(false); $('#examples').focus(); }
  });
  for (const [fileName, glyph, lines] of examples) {
    const button = make('button'); setText(button,glyph,fileName);
    button.onclick = () => {
      toggleMenu(false);
      replaceCurrent(() => loadText(lines.join('\n'),fileName,true));
    };
    menu.append(button);
  }
  function selectionState() {
    const label = $('#mask-selection');
    label.hidden = concealed || !(source.selectionEnd > source.selectionStart && source.value.slice(source.selectionStart,source.selectionEnd).trim());
  }
  source.addEventListener('select',selectionState);
  document.addEventListener('selectionchange', () => { if (document.activeElement === source) selectionState(); });
  $('#mask-selection').onmousedown = e => e.preventDefault();
  $('#mask-selection').onclick = () => {
    const value = source.value.slice(source.selectionStart,source.selectionEnd);
    if (!value.trim()) return;
    if (literals.length >= 32) { showError('Use up to 32 manual masks per document.'); return; }
    if (!literals.includes(value)) literals.push(value);
    source.setSelectionRange(0,0); run();
  };
  async function importFile(file) {
    if (!file) return;
    const id = ++readId;
    try {
      if (file.size > PromptShield.LIMIT * 4) throw Error('Choose a smaller UTF-8 text file.');
      const content = new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer()).replace(/\r\n?/g,'\n');
      if (id !== readId) return;
      validate(content);
      if (!content.trim()) throw Error('The selected file is empty.');
      replaceCurrent(() => {if(id!==readId)return;loadText(content,file.name,false);if(result)record(result,true);});
    } catch (e) {
      if (id === readId) showError(e instanceof TypeError ? 'Import a plain UTF-8 text file.' : e.message);
    }
  }
  $('#upload').onclick = () => $('#file').click();
  $('#file').onchange = e => { importFile(e.target.files[0]); e.target.value = ''; };
  const shell = $('#input-shell');
  for (const event of ['dragover','drop']) window.addEventListener(event,e => e.preventDefault());
  shell.ondragover = e => { if (e.dataTransfer.types.includes('Files')) $('.drop').hidden = false; };
  shell.ondragleave = e => { if (!shell.contains(e.relatedTarget)) $('.drop').hidden = true; };
  shell.ondrop = e => { e.preventDefault(); $('.drop').hidden = true; importFile(e.dataTransfer.files[0]); };
  $('#download').onclick = () => {
    if (!result) return;
    const url = URL.createObjectURL(new Blob([result.masked],{type:'text/plain;charset=utf-8'}));
    download(url,'promptshield-masked.txt');
    setTimeout(() => URL.revokeObjectURL(url),30000);
  };
  $('#copy').onclick = async () => {
    if (!result) return;
    const current = result;
    try { await navigator.clipboard.writeText(current.masked); }
    catch {
      if (result !== current) return;
      const range = document.createRange();
      range.selectNodeContents(output);
      const selection = getSelection();
      selection.removeAllRanges(); selection.addRange(range);
      let ok = false;
      try { ok = document.execCommand('copy'); } catch {}
      if (!ok) return notify('Output selected. Press Ctrl / ⌘ + C to copy.');
      selection.removeAllRanges();
    }
    if (result !== current) return;
    setText($('#copy'),'Check','Copied');
    clearTimeout(copyTimer); copyTimer = setTimeout(resetCopy,2100);
  };

  function detailButton() {
    $('#review-filters').hidden=list.hidden||!result?.hits.length;
    $('#detail-toggle').setAttribute('aria-expanded', String(!list.hidden));
    $('#detail-toggle').replaceChildren(document.createTextNode(list.hidden ? 'Review matches' : 'Close review'),icon('ChevronDown'));
  }
  $('#detail-toggle').onclick = () => { list.hidden = !list.hidden; detailButton(); };
  function focusHit(i) {
    if (!result?.hits[i]) return;
    selected = i;
    document.querySelectorAll('.active').forEach(n => n.classList.remove('active'));
    const h = result.hits[i];
    const btn = groups.querySelector('[data-type="' + h.type + '"]');
    btn?.classList.add('active');
    list.children[i]?.classList.add('active');
    for (const [view,scroller] of [[paint,source],[output,output]]) {
      if(concealed&&view===paint)continue;
      const mark = view.querySelector('[data-match="' + i + '"]');
      mark.classList.add('active');
      const box = scroller.getBoundingClientRect(), region = mark.getBoundingClientRect();
      scroller.scrollTop += region.top - box.top - box.height/2;
      scroller.scrollLeft += region.left - box.left - 54;
    }
    if ($('.work').getBoundingClientRect().top < 0) $('.work').scrollIntoView({block:'start'});
  }
  function renderFindings() {
    groups.replaceChildren(); list.replaceChildren();
    const total = result?.hits.length || 0;
    $('#find-count').textContent = total;
    $('#detail-toggle').hidden = !total;
    detailButton();
    if (!total) {
      list.hidden=true;detailButton();
      groups.append(make('p','empty',result ? 'No patterns matched. Review names, unusual formats and private details manually.' : 'Scan your code to see matched values by type and line number.'));
      return;
    }
    for (const [kind,n] of Object.entries(result.counts)) {
      const indexes = result.hits.flatMap((h,i) => h.type === kind ? [i] : []);
      const card = make('button','finding'), content = make('span');
      card.dataset.type = kind;
      content.append(make('b','',types[kind][0]),make('small','',n === 1 ?
        'Line ' + result.hits[indexes[0]].line : n + ' matches'));
      card.append(tile(kind),content,icon('ChevronRight','last'));
      title(card, 'Highlight ' + types[kind][0] + (n>1 ? ' · Click again for next match' : ''));
      card.onclick = () => focusHit(indexes[(indexes.indexOf(selected)+1)%indexes.length]);
      groups.append(card);
    }
    reviewRows();
  }
  const builtIns = Object.keys(types).filter(k => k !== 'CUSTOM' && k !== 'MANUAL');
  $('#rule-count').textContent = builtIns.length;
  for (const kind of builtIns) {
    const row = make('div','rule-item'), content = make('div');
    content.append(make('b','',types[kind][0]),make('small','',types[kind][2]));
    row.append(tile(kind),content); $('#defaults').append(row);
  }
  function renderFields() {
    const customList = $('#custom-list');
    customList.replaceChildren();
    for (const field of [...defaults,...fields]) {
      const row = make('div','field-row');
      row.append(make('code','',field));
      if (defaults.includes(field)) row.append(make('small','','Managed'));
      else {
        const remove = make('button','iconbtn remove'); remove.append(icon('Trash2'));
        title(remove,'Remove ' + field);
        remove.onclick = () => {
          fields = fields.filter(f => f !== field);
          save('fields',fields); renderFields(); invalidate(); $('#field-error').hidden = true;
        };
        row.append(remove);
      }
      customList.append(row);
    }
  }
  $('#add-field').onsubmit = e => {
    e.preventDefault();
    const inp = $('#field-name'), val = inp.value.trim();
    const msg = $('#field-error');
    msg.hidden = false;
    if (!keyName.test(val)) { msg.textContent = 'Start with a letter or underscore. Use only letters, numbers, dots, dashes and underscores.'; return; }
    if (fields.length >= 50) { msg.textContent = 'Remove a field to stay within 50 local rules.'; return; }
    if ([...fields,...defaults].some(n => n.toLowerCase() === val.toLowerCase())) { msg.textContent = 'This field is already listed.'; return; }
    fields.push(val);
    inp.value = ''; msg.hidden = true;
    if (save('fields',fields)) notify('Field added. Scan again to apply the rule.');
    invalidate(); renderFields();
  };
  function dateKey(d) { return [d.getFullYear(), d.getMonth()+1, d.getDate()].join('-'); }
  function days() {
    return Array.from({length:7},(_,i) => { const d = new Date(); d.setDate(d.getDate()-6+i); return d; });
  }
  let activity = read('activity',{});
  function prune() {
    const clean = {};
    for (const day of days()) {
      const k = dateKey(day), saved = activity[k];
      if (!saved || !Number.isSafeInteger(saved.n) || saved.n < 0) continue;
      const counts = {};
      for (const kind of Object.keys(types)) if (Number.isSafeInteger(saved.counts?.[kind]) && saved.counts[kind] > 0) counts[kind] = saved.counts[kind];
      clean[k] = {n:saved.n, counts, files:Number.isSafeInteger(saved.files)&&saved.files>=0?saved.files:0};
    }
    activity = clean;
  }
  prune();
  if (Object.keys(activity).length || Object.keys(read('activity',{})).length) save('activity',activity);
  function record(data,file=false) {
    if(!$('#recording').checked)return;
    prune();
    const key = dateKey(new Date());
    const today = activity[key] ||= {n:0,counts:{}};
    today.n++;today.files=(today.files||0)+(file?1:0);
    for (const [kind,n] of Object.entries(data.counts)) today.counts[kind] = (today.counts[kind] || 0) + n;
    save('activity',activity);
  }
  function renderActivity() {
    prune();
    const stats = $('#stats'), week = $('#week'), breakdown = $('#breakdown');
    stats.replaceChildren(); week.replaceChildren(); breakdown.replaceChildren();
    const rows = Object.values(activity);
    const n = rows.reduce((a,b)=>a+b.n,0), max = Math.max(1,...rows.map(r => r.n));
    const totals = {};
    for (const entry of rows) for (const [k,v] of Object.entries(entry.counts)) totals[k] = (totals[k] || 0) + v;
    const found = Object.values(totals).reduce((a,b)=>a+b,0);
    const critical=PromptShield.assess(totals).critical;
    const fileCount=rows.reduce((n,r)=>n+(r.files||0),0);
    for (const [text,value] of [['Scans run',n],['Values masked',found],['Critical matches',critical],['Files scanned',fileCount]]) {
      const el = make('div','panel info-block stat'); el.append(make('p','',text),make('strong','',value.toLocaleString())); stats.append(el);
    }
    for (const d of days()) {
      const k = dateKey(d), scans = activity[k]?.n || 0;
      const el = make('div','day'), track = make('div','track'), bar = make('div');
      bar.style.height = (100 * scans / max) + '%'; track.append(bar);
      el.title = d.toLocaleDateString() + ' · ' + scans + ' scans';
      el.append(make('strong','',scans),track,make('span','',d.toLocaleDateString('en',{weekday:'short'})));
      week.append(el);
    }
    for (const [kind,total] of Object.entries(totals).sort((a,b) => b[1]-a[1])) {
      const el = make('div','break-item');
      el.append(tile(kind),make('span','',types[kind][0]),make('strong','',total.toLocaleString()));
      breakdown.append(el);
    }
    if (!found) breakdown.append(make('p','',n ? 'No matches in these scans.' : 'Run a scan to see the types of values masked.'));
    $('#clear-history').disabled = !n;
  }
  $('#clear-history').onclick = () => modal('Clear activity?', '<p>This removes the seven-day counts from this device. Your custom rules stay in place.</p>',
    'Clear activity', () => { activity = {}; if (save('activity',activity)) notify('Activity cleared'); renderActivity(); });
  // The batch view retains only masked results. Discard it on navigation away from the page or a rule change.
  let batch=[],batchIndex=0,batchId=0,accepted=new Set();
  const resetBatch=()=>{
    batchId++;batch=[];batchIndex=0;accepted.clear();$('#batch-input').value='';
    $('#batch-list').replaceChildren();$('#batch-preview').replaceChildren();
    $('#batch-name').textContent='Masked file';$('#batch-results').hidden=true;$('#batch-clear').disabled=true;
    $('#batch-save').disabled=true;$('#batch-add').disabled=false;
    $('#batch-msg').textContent='Files stay in this tab. The masked copies use numbered file names.';
    $('#batch-warning').textContent='';
  };
  function batchProgress(){
    $('#batch-save').disabled=!batch.length||accepted.size!==batch.length;
    $('#batch-total').textContent=accepted.size+' of '+batch.length+' files reviewed';
    for(const [i,btn]of Array.from($('#batch-list').children).entries()){
      btn.setAttribute('aria-pressed',String(i===batchIndex));
      btn.children[0].textContent='File '+(i+1)+' · '+batch[i].suffix+(accepted.has(i)?' · Reviewed':'');
    }
  }
  function preview(i){
    batchIndex=i;
    const {result,suffix}=batch[i];
    $('#batch-name').textContent='File '+(i+1)+' · '+suffix;
    $('#batch-preview').textContent=result.masked;$('#batch-preview').scrollTop=0;
    $('#batch-score').textContent='Input risk '+result.risk.score+'/100';
    $('#batch-check').checked=accepted.has(i);
    $('#batch-warning').hidden=!result.warnings.length;
    $('#batch-warning').textContent=result.warnings.length?'Suspicious instructions may remain on lines '+result.warnings.slice(0,8).map(w=>w.line).join(', ')+'. Review before exporting.':'';
    batchProgress();
  }
  async function batchRead(files){
    const picked=Array.from(files);if(!picked.length)return;
    resetBatch();
    const id=batchId;$('#batch-add').disabled=true;$('#batch-clear').disabled=false;
    $('#batch-msg').textContent='Scanning on this device…';
    try {
      if(!validPolicy)throw Error('Masking rules are unavailable. Reload before scanning.');
      const received=await PromptShieldTools.files(picked,[...new Set([...defaults,...fields])]);
      if(id!==batchId)return;
      batch=received;
      let n=0;
      batch.forEach(({result},i)=>{
        n+=result.hits.length;record(result,true);
        const b=make('button','batch-row');
        b.append(make('b'),make('small','',result.hits.length+' masked · '+result.risk.level));
        b.onclick=()=>preview(i);$('#batch-list').append(b);
      });
      $('#batch-msg').textContent=n+' values masked across '+batch.length+' files. Review each file to enable the ZIP download.';
      $('#batch-results').hidden=false; preview(0);
    }catch(e){if(id===batchId){resetBatch();$('#batch-msg').textContent=e.message;}}
    finally{if(id===batchId)$('#batch-add').disabled=false;}
  }
  function chooseBatch(files){
    const copy=Array.from(files);if(!copy.length)return;
    if(batch.length)modal('Replace this batch?','<p>Your current masked copies and review marks will be cleared.</p>','Replace',()=>batchRead(copy));
    else batchRead(copy);
  }
  $('#batch-add').onclick=()=>$('#batch-input').click();
  $('#batch-input').onchange=e=>{chooseBatch(e.target.files);e.target.value='';};
  const drop=$('#batch-drop');
  drop.ondragover=e=>{e.preventDefault();drop.classList.add('over');};
  drop.ondragleave=()=>drop.classList.remove('over');
  drop.ondrop=e=>{e.preventDefault();drop.classList.remove('over');chooseBatch(e.dataTransfer.files);};
  $('#batch-clear').onclick=resetBatch;
  $('#batch-check').onchange=()=>{
    if($('#batch-check').checked)accepted.add(batchIndex);else accepted.delete(batchIndex);
    batchProgress();
  };
  $('#batch-save').onclick=()=>{
    if(batch.length&&accepted.size===batch.length)saveBlob(PromptShieldTools.zip(batch),'promptshield-masked.zip');
  };
  $('#batch-report').onclick=()=>saveReport({format:'promptshield-batch-1',files:batch.map((item,i)=>({
    number:i+1,reviewed:accepted.has(i),inputRisk:item.result.risk,counts:item.result.counts,
    instructionWarnings:item.result.warnings.length
  }))},'promptshield-batch.json');
  if(globalThis.PROMPTSHIELD_TEAM){
    const team=$('#team-note');team.hidden=false;
    team.append(make('h2','','Team workspace · '+globalThis.PROMPTSHIELD_TEAM),
      make('p','',defaults.length+' managed field names apply here. Personal rules stay on this device. Your team receives no code or scan history.'));
  }
  $('#recording').checked=read('recording',true)!==false;
  $('#recording').onchange=()=>{save('recording',$('#recording').checked);notify($('#recording').checked?'Activity resumed':'Activity paused. Existing counts are unchanged.');};
  $('#activity-export').onclick=()=>{prune();saveReport({format:'promptshield-activity-1',days:activity},'promptshield-counts.json');};
  window.addEventListener('pagehide',()=>{resetBatch();discardReply();});

  function route() {
    const section = ['scanner','batch','rules','activity'].includes(location.hash.slice(1)) ? location.hash.slice(1) : 'scanner';
    for (const a of document.querySelectorAll('nav a')) {
      const on = a.hash === '#' + section;
      $(a.hash).hidden = !on;
      if (on) a.setAttribute('aria-current','page');
      else a.removeAttribute('aria-current');
    }
    if (section === 'activity') renderActivity();
    if (section === 'scanner') { syncOutput(); syncSource(); }
    document.title = $('#' + section + '-title').textContent + ' · PromptShield';
    window.scrollTo(0,0);
  }
  window.addEventListener('hashchange',route);
  window.addEventListener('storage', e => {
    if(e.key===prefix+'recording'||!e.key)$('#recording').checked=read('recording',true)!==false;
    if (e.key === prefix + 'fields' || !e.key) {
      const updated = read('fields', []);
      fields = Array.isArray(updated) ? updated.filter(n => typeof n === 'string' && keyName.test(n)).slice(0,50) : [];
      renderFields(); invalidate();
    }
    if (e.key === prefix + 'activity' || !e.key) {
      activity = read('activity',{}); renderActivity();
    }
  });
  if (profile) {
    window.addEventListener('pageshow', event => {
      if (event.persisted) window.location.reload();
    });
  }
  window.addEventListener('pagehide', () => {
    clearTimeout(liveTimer);if (dirty || literals.length) loadText('');
  });
  renderFields();
  loadText(examples[0][2].join('\n'),examples[0][0],true);
  route();

})();
