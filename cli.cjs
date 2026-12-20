#!/usr/bin/env node
'use strict';
// A single input stream, a single masked result. Never prints the source or writes a log.
const fs = require('node:fs');
const {scan,LIMIT} = require('./dist/engine.js');
require('./dist/policy.js');
const args = process.argv.slice(2);
if (args.includes('--help')) {
  console.log('node cli.cjs [--field TENANT_ID] [--check] [file|-]\nRead one UTF-8 file or stdin. --check returns 1 on a match and prints only counts.');
  process.exit(0);
}
(async () => {
  let path = null, check = false;
  const fields = [...(globalThis.PROMPTSHIELD_FIELDS || [])];
  while (args.length) {
    const arg = args.shift();
    if (arg === '--check') check = true;
    else if (arg === '--field' && args.length) fields.push(args.shift());
    else if (!path && (!arg.startsWith('-') || arg === '-')) path = arg;
    else throw Error();
  }
  const stream = !path || path === '-' ? process.stdin : fs.createReadStream(path);
  let bytes = 0;
  const chunks = [];
  for await (const chunk of stream) {
    bytes += chunk.length;
    if (bytes > LIMIT*4) throw Error();
    chunks.push(chunk);
  }
  const input = new TextDecoder('utf-8',{fatal:true}).decode(Buffer.concat(chunks));
  const result = scan(input,{fields});
  if (check) {
    console.log(JSON.stringify({matches:result.hits.length,types:result.counts,...(result.warnings.length?{instructionWarnings:result.warnings.length}:{})}));
    process.exitCode = (result.hits.length || result.warnings.length) ? 1 : 0;
  } else {
    process.stdout.write(result.masked);
    if(result.warnings.length)console.error('Possible prompt injection. Review flagged instructions in the original.');
    console.error('Review the masked text before sharing. Pattern matching can miss sensitive details.');
  }
})().catch(() => {
  console.error('Cannot scan. Check the input, UTF-8 encoding, size or arguments. Run with --help for usage.');
  process.exitCode = 2;
});
