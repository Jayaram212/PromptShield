'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {scan} = require('../dist/engine.js');
const {spawnSync} = require('node:child_process');
const path = require('node:path');
const inline = (name, before, expected, options) => test(name, () => {
  const {masked,hits} = scan(before,options);
  assert.equal(masked,expected);
  for (const h of hits) {
    assert.equal(masked.slice(h.outStart,h.outEnd), h.label);
    assert.equal(h.line, before.slice(0,h.start).split('\n').length);
    assert.equal(Object.hasOwn(h,'raw'),false);
  }
});
// 25 scenarios x four variations each. Expected output is independent of the scanner.
for (const i of [1,2,3,4]) {
  const v = 'fake_demo_' + i;
  const mail = 'test' + i + '@example.com';
  const ip = '192.0.2.' + i;
  const prefix = 'fixture '+i+' / ';
  const cases = [
    ['dotenv email','ADMIN_EMAIL='+mail,'ADMIN_EMAIL=[EMAIL_1]'],
    ['quoted email',"email='"+mail+"'","email='[EMAIL_1]'"],
    ['same address',mail+' then '+mail,'[EMAIL_1] then [EMAIL_1]'],
    ['api key','STRIPE_API_KEY=sk_test_'+v,'STRIPE_API_KEY=[API_KEY_1]'],
    ['private host','DB_HOST='+ip+':5432','DB_HOST=[IP_ADDRESS_1]:5432'],
    ['complex password','DB_PASSWORD='+v+'#a&c!','DB_PASSWORD=[PASSWORD_1]'],
    ['python secret','client_secret = "'+v+' demo"','client_secret = "[PASSWORD_1]"'],
    ['js assignment',"const apiKey = '"+v+"';","const apiKey = '[API_KEY_1]';"],
    ['json values','{"apiKey":"'+v+'","password":"'+v+'"}','{"apiKey":"[API_KEY_1]","password":"[PASSWORD_1]"}'],
    ['connection','postgres://demo:'+v+'@'+ip+'/db','postgres://[CREDENTIALS_1]@[IP_ADDRESS_1]/db'],
    ['token header','Authorization: Bearer '+v,'Authorization: Bearer [TOKEN_1]'],
    ['token parameter','?access_token='+v+'&limit=10','?access_token=[TOKEN_1]&limit=10'],
    ['cust id','CUST-123'+i+' got HTTP 502','[CUSTOMER_ID_1] got HTTP 502'],
    ['phone','Mobile: +91 00000 0000'+i,'Mobile: [PHONE_1]'],
    ['PEM block','-----BEGIN PRIVATE KEY-----\n'+v+'\n-----END PRIVATE KEY-----','[PRIVATE_KEY_1]\n\n'],
    ['custom field','TENANT_ID='+v,'TENANT_ID=[CUSTOM_1]',{fields:['tenant_id']}],
    ['manual mask','team='+v+' '+v,'team=[SELECTION_1] [SELECTION_1]',{literals:[v]}],
    ['public port','DB_PORT=543'+i,'DB_PORT=543'+i],
    ['ordinary text','Example '+i+' returned 502','Example '+i+' returned 502'],
    ['unrelated error','ERR-123'+i,'ERR-123'+i],
    ['invalid IP','300.0.0.'+i,'300.0.0.'+i],
    ['public URL','https://example.org/q/'+i,'https://example.org/q/'+i],
    ['number','order_id=123456789'+i,'order_id=123456789'+i],
    ['not a password','password_length='+i,'password_length='+i],
    ['ordinary code','return value * '+i+';','return value * '+i+';']
  ];
  for (const [name,src,want,opts] of cases) inline(prefix+name,src,want,opts);
}
inline('reserved labels','[EMAIL_1] a@example.com b@example.com','[EMAIL_1] [EMAIL_2] [EMAIL_3]');
inline('inner value overlap','password="person@example.com something"','password="[PASSWORD_1]"');
inline('truncated PEM','-----BEGIN RSA PRIVATE KEY-----\nexample','[PRIVATE_KEY_1]\n');
inline('customer with boundary','XCUST-1234 CUST-1234','XCUST-1234 [CUSTOMER_ID_1]');
inline('blank','', '');
inline('unrelated host syntax','DB_HOST=localhost','DB_HOST=localhost');
inline('two secrets','API_KEY=foo\nAPI_KEY=bar','API_KEY=[API_KEY_1]\nAPI_KEY=[API_KEY_2]');
inline('CRLF and emoji','🌍\r\nAPI_KEY=foo\r\n','🌍\r\nAPI_KEY=[API_KEY_1]\r\n');
inline('JWT form','eyJdemo1.123456.789012','[TOKEN_1]');
inline('plain token','ghp_sample_demo_only','[API_KEY_1]');
inline('HTTP basic','Authorization: Basic aGVsbG8=','Authorization: Basic [TOKEN_1]');
inline('exact telephone','tel: (202) 555-0148','tel: [PHONE_1]');
inline('mask unique values once','API_KEY=foo\nAPI_KEY=foo','API_KEY=[API_KEY_1]\nAPI_KEY=[API_KEY_1]');
inline('keep reference','DB_PASSWORD=${DB_PASSWORD}','DB_PASSWORD=${DB_PASSWORD}');
inline('already masked','API_KEY=[API_KEY_1]','API_KEY=[API_KEY_1]');
inline('code as text','<b>alex@example.org</b>','<b>[EMAIL_1]</b>');
test('rejects excessive and binary input',()=>{
  for(const input of ['\0','x'.repeat(100001),'\n'.repeat(4000),'x@example.org '.repeat(1501)]) assert.throws(()=>scan(input));
});
test('bad field name',()=>assert.throws(()=>scan('foo',{fields:['bad*']})));
test('CLI masks stdin, never prints raw inputs to stderr',()=>{
 const {stdout,stderr,status} = spawnSync(process.execPath,[path.join(__dirname,'../cli.cjs'),'--field','USER_ROLE'],{input:'USER_ROLE=sampledemo',encoding:'utf8'});
 assert.equal(status,0);assert.equal(stdout,'USER_ROLE=[CUSTOM_1]');assert(!stderr.includes('sampledemo'));
});
test('CLI check reports counts only',()=>{
 const {stdout,status}=spawnSync(process.execPath,[path.join(__dirname,'../cli.cjs'),'--check'],{input:'USER_PASSWORD=fake',encoding:'utf8'});
 assert.equal(status,1);assert.deepEqual(JSON.parse(stdout),{matches:1,types:{PASSWORD:1}});
});
