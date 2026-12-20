'use strict';
const button=document.getElementById('scan'),statusText=document.getElementById('status');
button.onclick=async()=>{
  button.disabled=true;
  try{
    const [tab]=await chrome.tabs.query({active:true,currentWindow:true});
    const allowed=['https://chatgpt.com','https://claude.ai','https://gemini.google.com'];
    const origin=new URL(tab.url).origin;
    if(!allowed.includes(origin)){statusText.textContent='Open a supported chat in the active tab.';return;}
    const target={tabId:tab.id};
    await chrome.scripting.executeScript({target,files:['engine.js']});
    const [{result}]=await chrome.scripting.executeScript({target,args:[origin],func:(expected)=>{
      if(location.origin!==expected||!globalThis.PromptShield)return null;
      const selectors={
        'https://chatgpt.com':'#prompt-textarea',
        'https://claude.ai':'[contenteditable="true"].ProseMirror, [data-testid="chat-input"][contenteditable="true"]',
        'https://gemini.google.com':'rich-textarea [contenteditable="true"]'
      };
      const editor=[...document.querySelectorAll(selectors[expected])].find(n=>n.getClientRects().length&&(n.isContentEditable||n.tagName==='TEXTAREA'));
      if(!editor)return null;
      const text=editor.tagName==='TEXTAREA'?editor.value:editor.innerText;
      if(!text?.trim())return {empty:true};
      try{
        const scan=globalThis.PromptShield.scan(text);
        return {hits:scan.hits.length,warnings:scan.warnings.length};
      }catch{return {error:true};}
    }});
    statusText.textContent=!result?'No supported draft editor was found. Check the snippet in PromptShield.':
      result.error?'Scan incomplete. Try a smaller snippet in the scanner.':result.empty?'Your draft is empty.':
      (result.hits||result.warnings)?'Review before sending. Sensitive matches: '+result.hits+'. Suspicious instructions: '+result.warnings+'.':
      'No patterns matched. Check the draft manually before sending.';
  }catch{statusText.textContent='Could not check this tab. Use the local scanner.';}
  finally{button.disabled=false;}
};
