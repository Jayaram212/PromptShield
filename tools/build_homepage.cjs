'use strict';
const fs = require('node:fs'), path=require('node:path'),vm=require('node:vm');
const dest=path.resolve(__dirname,'../backend/homepage.html');
const glyphs=vm.runInNewContext(fs.readFileSync(path.resolve(__dirname,'../dist/icons.js'),'utf8')+'\nglyphs');
const page=fs.readFileSync(path.join(__dirname,'home-template.html'),'utf8').replace(/\{\{(\w+)\}\}/g,(_,name)=>{
  if(!glyphs[name])throw Error(name);
  return '<svg viewBox="0 0 24 24" aria-hidden="true">'+glyphs[name]+'</svg>';
});
fs.writeFileSync(dest,page);
