/* PromptShield. All detection is local. Offsets are UTF-16 indexes for textarea selection. */
(function (root) {
  'use strict';
  const LIMIT = 100000;
  const MAX_LINES = 4000;
  const MAX_HITS = 1500;
  const types = {
    KEY: ['API key', 'KeyRound', 'API keys in configuration fields and common token formats.', 'API_KEY'],
    PASSWORD: ['Password', 'LockKeyhole', 'Password, passphrase and secret fields in code or configuration.', 'PASSWORD'],
    TOKEN: ['Access token', 'Fingerprint', 'Authorization headers, session tokens and JWT-like strings.', 'TOKEN'],
    PRIVATE: ['Private key', 'FileKey', 'PEM private key blocks, including incomplete blocks.', 'PRIVATE_KEY'],
    CONNECTION: ['URL credentials', 'Database', 'Usernames and passwords before the host in connection URLs.', 'CREDENTIALS'],
    EMAIL: ['Email address', 'Mail', 'Common email addresses in code, text and logs.', 'EMAIL'],
    IP: ['IP address', 'Globe', 'Valid dotted IPv4 addresses, including private network addresses.', 'IP_ADDRESS'],
    PHONE: ['Phone number', 'Phone', 'Labelled phone numbers and international numbers starting with +.', 'PHONE'],
    CUSTOMER: ['Customer ID', 'IdCard', 'Customer IDs such as CUST-1234.', 'CUSTOMER_ID'],
    CUSTOM: ['Custom field', 'Braces', 'Values of the field names you specify.', 'CUSTOM'],
    MANUAL: ['Your selection', 'MousePointerClick', 'All exact occurrences of text you selected for this scan.', 'SELECTION']
  };
  const keyName = /^[A-Za-z_][A-Za-z0-9_.-]{0,63}$/;
  function fieldKind(name, custom) {
    const canonical = name.replace(/([a-z0-9])([A-Z])/g, '$1_$2').toLowerCase().replace(/[.-]/g, '_');
    if (custom.has(name.toLowerCase())) return 'CUSTOM';
    if (/(^|_)(api_?key|access_?key(_id)?|secret_?key|signing_?key|private_?key|publishable_?key)$/.test(canonical)) return 'KEY';
    if (/(^|_)(password|passwd|pass|pwd|secret|passphrase|clientsecret)$/.test(canonical)) return 'PASSWORD';
    if (/(^|_)(token|auth|authorization|session_?id|session_?key|bearer|cookie|access_?token|refresh_?token|authtoken)$/.test(canonical)) return 'TOKEN';
    if (/^(phone|phone_number|tel|telephone|mobile|mobile_number)$/.test(canonical)) return 'PHONE';
  }
  function validate(text) {
    if (typeof text !== 'string' || text.includes('\0')) throw Error('Choose a UTF-8 text file.');
    if (text.length > LIMIT || text.split('\n').length > MAX_LINES) {
      throw Error('Use up to 100,000 characters and 4,000 lines. Split a larger file before scanning.');
    }
  }

  function scan(text, {fields = [], literals = []} = {}) {
    validate(text);
    const custom = new Set(fields.map(n => n.toLowerCase()));
    if (fields.length > 100 || fields.some(n => !keyName.test(n))) throw Error('Invalid custom field name or too many rules.');
    if (literals.length > 32) throw Error('Use up to 32 manual masks in one scan.');
    const candidates = [];
    function add(start, end, type, priority = 0) {
      if (end <= start) return;
      if (candidates.length > MAX_HITS * 5) throw Error('Too many matches. Scan a smaller section.');
      candidates.push({start, end, type, priority});
    }
    function detect(regex, type, part = 0, priority = 0) {
      for (const hit of text.matchAll(regex)) add(...hit.indices[part], type, priority);
    }

    // Find the closing marker once for each block, then skip its contents.
    const pem = /-----BEGIN (?:[A-Z0-9 ]{1,36} )?PRIVATE KEY-----/g;
    let begin;
    while ((begin = pem.exec(text))) {
      const endMark = begin[0].replace('BEGIN', 'END');
      const endAt = text.indexOf(endMark, pem.lastIndex);
      const end = endAt === -1 ? text.length : endAt + endMark.length;
      add(begin.index, end, 'PRIVATE', 12);
      pem.lastIndex = end;
    }
    detect(/\b[a-z][\w+.-]{1,24}:\/\/([^\s\/?#@"'<>]+(?::[^\s\/?#@"'<>]*)?)@/gid, 'CONNECTION', 1, 9);
    // Field scanner understands quoted strings with escaped delimiters and common config syntax.
    const field = /(?:^|[^\w.-])(["'\x60]?)([a-zA-Z_][a-zA-Z0-9_.-]{0,90})\1[ \t]*(?:=>|:=|=(?!=)|:)[ \t]*/gm;
    let m;
    while ((m = field.exec(text))) {
      const type = fieldKind(m[2], custom);
      if (!type) { field.lastIndex = Math.max(m.index + 1, field.lastIndex - 1); continue; }
      let start = field.lastIndex;
      let end = start;
      const q = text[start];
      if (q === '"' || q === "'" || q === '\x60') {
        start++;
        end = start;
        while (end < text.length && text[end] !== q && text[end] !== '\n') {
          if (text[end] === '\\' && text[end+1] !== '\n' && end + 1 < text.length) end++;
          end++;
        }
      } else {
        if (type === 'TOKEN') start += (/^(?:Bearer|Basic)[ \t]+/i.exec(text.slice(start, start+16))?.[0].length || 0);
        if (type === 'PHONE') {
          const phone = /^\+?\(?(?:\d[ .()/-]{0,3}){6,14}\d(?!\d)/.exec(text.slice(start, start+65));
          if (!phone) continue;
          end = start + phone[0].length;
        } else {
          end = start;
          // An unquoted .env password can contain &, commas, braces and semicolons.
          const head = text.slice(Math.max(0,start-160),start).split('\n').at(-1);
          const env = /^[ \t]*(?:export[ \t]+)?[\w.-]+[ \t]*=[ \t]*$/.test(head);
          const stop = env ? /\s/ : /[\s,;&}"'\x60]/;
          while (end < text.length && !stop.test(text[end])) end++;
        }
      }
      const val = text.slice(start, end);
      if (!val || /^\[(?:API_KEY|PASSWORD|TOKEN|PRIVATE_KEY|CREDENTIALS|EMAIL|IP_ADDRESS|PHONE|CUSTOMER_ID|CUSTOM|SELECTION)_\d+\]$/.test(val)) continue;
      // Keep variable references, empty container starts and obvious nulls readable.
      if (/^(?:\$\{[A-Za-z0-9_]+\}|null|None|undefined|\{|\[)$/.test(val)) continue;
      add(start, end, type, 6);
      field.lastIndex = end;
    }
    detect(/\b(?:Bearer|Basic)[ \t]+([a-zA-Z0-9._~+\/=-]{4,})/gid, 'TOKEN', 1, 5);
    detect(/\b(?:sk[-_](?:test_|live_|proj-)?|pk_(?:test|live)_|gh[pousr]_|github_pat_|xox[baprs]-|AIza)[A-Za-z0-9_-]{8,}/gd, 'KEY', 0, 4);
    detect(/\b(?:AKIA|ASIA)[A-Z0-9]{16}\b/gd, 'KEY', 0, 4);
    detect(/\beyJ[\w-]{5,}\.[\w-]{5,}\.[\w-]{5,}\b/gd, 'TOKEN', 0, 4);
    detect(/[a-zA-Z0-9._%+-][a-zA-Z0-9._%+'-]{0,63}@[a-zA-Z0-9.-]{1,253}\.[a-zA-Z]{2,63}\b/gd, 'EMAIL', 0, 1);
    for (const hit of text.matchAll(/\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b/g)) {
      if (hit[0].split('.').every(octet => Number(octet) <= 255)) add(hit.index, hit.index + hit[0].length, 'IP');
    }
    detect(/(?<!\w)\+\d(?:[ \t().-]{0,3}\d){8,14}(?!\d)/gd, 'PHONE');
    detect(/\bCUST-\d{4,12}\b/gid, 'CUSTOMER');
    for (const literal of literals) {
      if (!literal) continue;
      let pos = 0;
      while ((pos = text.indexOf(literal, pos)) >= 0) {
        add(pos, pos + literal.length, 'MANUAL', 11);
        pos += literal.length;
      }
    }

    // Merge intersecting intervals. A nested email must never split a larger password.
    candidates.sort((a,b) => a.start - b.start || b.priority - a.priority || b.end - a.end);
    const hits = [];
    for (const item of candidates) {
      const last = hits.at(-1);
      if (!last || item.start >= last.end) hits.push(item);
      else {
        last.end = Math.max(last.end, item.end);
        if (item.priority > last.priority) { last.type = item.type; last.priority = item.priority; }
      }
    }
    if (hits.length > MAX_HITS) throw Error('More than 1,500 matches. Scan a smaller section.');
    const reserved = new Set(text.match(/\[[A-Z_]+_\d+\]/g) || []);
    const seen = new Map(), counters = {}, counts = {};
    let line = 1, cursor = 0, masked = '';
    for (const hit of hits) {
      const {start, end, type} = hit;
      const raw = text.slice(start, end);
      const prefix = text.slice(cursor, start);
      const id = type + ':' + raw;
      if (!seen.has(id)) {
        let tag;
        do {
          counters[type] = (counters[type] || 0) + 1;
          tag = '[' + types[type][3] + '_' + counters[type] + ']';
        } while (reserved.has(tag));
        seen.set(id, tag);
      }
      counts[type] = (counts[type] || 0) + 1;
      line += prefix.split('\n').length - 1;
      hit.line = line;
      hit.label = seen.get(id);
      masked += prefix;
      hit.outStart = masked.length;
      masked += hit.label;
      hit.outEnd = masked.length;
      const extra = raw.match(/\r\n?|\n/g) || [];
      line += extra.length;
      masked += extra.join('');
      cursor = end;
      delete hit.priority;
    }
    return {masked: masked + text.slice(cursor), hits, counts};
  }

  const api = {scan, validate, types, keyName, LIMIT, MAX_LINES};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.PromptShield = api;
})(globalThis);
