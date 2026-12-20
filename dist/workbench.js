// Shared review and export utilities. Leave all source and filename data out of reports.
(function(root){
  'use strict';
  const engine=typeof module==='object'?require('./engine.js'):root.PromptShield;
  function report(result,checked=new Set()){
    const findings=result.hits.map(({type,line},i)=>({type,line,reviewed:checked.has(i)}));
    return {format:'promptshield-review-1',inputRisk:result.risk,counts:{...result.counts},findings,
      instructionWarnings:result.warnings.map(({line,kind})=>({line,kind})),
      note:'Heuristic review only. Missed secrets and false positives are possible.'};
  }
  async function files(items,fields){
    const list=Array.from(items);
    if(!list.length||list.length>20)throw Error('Choose between 1 and 20 text files.');
    if(list.some(f=>f.size>engine.LIMIT*4)||list.reduce((n,f)=>n+f.size,0)>2000000)
      throw Error('Choose smaller text files. The total size limit is 2 MB per batch.');
    const out=[];
    for(const [i,file] of list.entries()){
      try{
        const input=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer()).replace(/\r\n?/g,'\n');
        if(!input.trim())throw Error('The file is empty.');
        const result=engine.scan(input,{fields});
        const suffix=/\.(env|txt|py|js|jsx|ts|tsx|java|go|rb|php|sh|json|ini|log|toml|ya?ml|xml|sql|csv|md|conf|properties)$/i.exec(file.name)?.[1].toLowerCase()||'txt';
        out.push({index:i+1,suffix,result});
      }catch(err){
        const msg=err instanceof TypeError?'Please choose a UTF-8 text file.':err.message;
        throw Error('File '+(i+1)+' could not be scanned. '+msg+' No partial results were exported.');
      }
    }
    return out;
  }
  const crcTable=Uint32Array.from({length:256},(_,i)=>{
    let x=i;
    for(let k=0;k<8;k++)x=x&1?(x>>>1)^0xedb88320:x>>>1;
    return x>>>0;
  });
  function checksum(bytes){let c=0xffffffff;for(const b of bytes)c=(c>>>8)^crcTable[(c^b)&255];return (~c)>>>0;}
  // A ZIP with stored UTF-8 text entries, fixed dates and generated paths only.
  function zip(scans){
    if(!scans.length||scans.length>20)throw Error('Scan a batch before exporting.');
    const entries=[],directory=[],enc=new TextEncoder();
    let offset=0,ds=0;
    for(const [i,item] of scans.entries()){
      const suffix=/^[a-z]{1,10}$/.test(item.suffix)?item.suffix:'txt';
      const name=enc.encode('masked-'+String(i+1).padStart(2,'0')+'.'+suffix);
      const data=enc.encode(item.result.masked),crc=checksum(data);
      const header=new Uint8Array(30);
      const a=new DataView(header.buffer);
      a.setUint32(0,0x04034b50,true);a.setUint16(4,20,true);a.setUint16(6,2048,true);
      a.setUint16(12,33,true);a.setUint32(14,crc,true);a.setUint32(18,data.length,true);
      a.setUint32(22,data.length,true);a.setUint16(26,name.length,true);
      const central=new Uint8Array(46);
      const d=new DataView(central.buffer);
      d.setUint32(0,0x02014b50,true);d.setUint16(4,20,true);central.set(header.subarray(4),6);
      d.setUint32(42,offset,true);directory.push(central,name);ds+=central.length+name.length;
      entries.push(header,name,data);offset+=header.length+name.length+data.length;
    }
    const end=new Uint8Array(22),d=new DataView(end.buffer);
    d.setUint32(0,0x06054b50,true);d.setUint16(8,scans.length,true);d.setUint16(10,scans.length,true);
    d.setUint32(12,ds,true);d.setUint32(16,offset,true);
    return new Blob([...entries,...directory,end],{type:'application/zip'});
  }
  const api={report,files,zip};
  if(typeof module==='object')module.exports=api;
  else root.PromptShieldTools=api;
})(globalThis);
