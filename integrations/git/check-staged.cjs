'use strict';
const {execFileSync}=require('node:child_process');
const {scan,LIMIT}=require('./engine.js');
function git(args,n=4*1024*1024){return execFileSync('git',args,{maxBuffer:n,stdio:['ignore','pipe','pipe']});}
try{
  const files=git(['diff','--cached','--name-only','-z','--diff-filter=ACMR','--no-renames']).toString('utf8').split('\0').filter(Boolean);
  let checked=0,skipped=0,flagged=0,matches=0;
  for (const file of files){
    const spec=':'+file;
    if(git(['cat-file','-t',spec]).toString().trim()!=='blob'){skipped++;continue;}
    const size=Number(git(['cat-file','-s',spec]).toString());
    if(size>LIMIT*4)throw Error('size');
    const content=git(['cat-file','blob',spec],LIMIT*4+1024);
    if(content.includes(0)){skipped++;continue;}
    const text=new TextDecoder('utf8',{fatal:true}).decode(content);
    const {hits,warnings}=scan(text);
    checked++;
    if(hits.length||warnings.length){flagged++;matches+=hits.length+warnings.length;}
  }
  console.error('PromptShield checked '+checked+' staged text files. Skipped binary or non-file entries: '+skipped+'.');
  if(flagged){console.error('Commit paused. Review '+matches+' possible exposures or suspicious instructions across '+flagged+' staged files. No contents printed.');process.exitCode=1;}
}catch{console.error('PromptShield could not scan all staged files. Check file size, UTF-8 encoding and Git configuration.');process.exitCode=2;}
