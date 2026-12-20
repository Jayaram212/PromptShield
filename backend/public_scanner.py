"""Guest mode permits only the standalone scanner assets. No customer API or policy."""
import json
import os
import re
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, RedirectResponse, Response

STATIC = frozenset({
    'app.js','workbench.js','engine.js','styles.css','icons.js','promptshield-extension.zip',
    'assets/brand.svg','assets/chrome.svg','assets/DMSans_400Regular.ttf',
    'assets/DMSans_700Bold.ttf','assets/DMMono_400Regular.ttf',
    'assets/dm-mono-LICENSE.txt','assets/dm-sans-LICENSE.txt','assets/lucide-LICENSE.txt',
})
GUEST_JS = "globalThis.PROMPTSHIELD_FIELDS = [];"

def guest(path, web):
    if path == "/guest":
        return RedirectResponse("/guest/", 307)
    key = path.removeprefix("/guest/")
    if key == "policy.js":
        return Response(GUEST_JS, media_type="application/javascript")
    if key in ("", "index.html"):
        html = (web / "index.html").read_text(encoding="utf-8")
        html = html.replace('<html lang="en">', '<html lang="en" data-ps-account="guest">', 1)
        html = html.replace('href="#scanner"><img', 'href="/"><img',1)
        html = html.replace('<div class="tools">','<div class="tools"><a class="scanner-home" href="/signin">Sign in</a>',1)
        return HTMLResponse(html)
    if key in STATIC and (web/key).is_file():
        return FileResponse(web/key)
    return PlainTextResponse("Page not found.",404)

def team_policy(uid, is_owner):
    """Send only the assigned workspace name and managed field names. Never send membership."""
    raw = os.getenv("PROMPTSHIELD_TEAM","").strip()
    if not raw:
        return None
    try:
        data=json.loads(raw)
        members=data["members"]
        fields=data["fields"]
        name=data["name"]
        if not isinstance(members,list) or not all(isinstance(item,str) and 1<=len(item)<=128 for item in members):
            raise ValueError()
        if not is_owner and uid not in members:
            return None
        if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,63}",name):
            raise ValueError()
        if not isinstance(fields,list) or len(fields)>50 or not all(isinstance(f,str) and re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_.-]{0,63}",f) for f in fields):
            raise ValueError()
        script="globalThis.PROMPTSHIELD_TEAM = "+json.dumps(name)+";\n"
        script+="globalThis.PROMPTSHIELD_FIELDS = "+json.dumps(list(dict.fromkeys(fields)))+";"
        return Response(script,media_type="application/javascript")
    except (KeyError, ValueError, TypeError, RecursionError):
        # The UI refuses to scan in a workspace if its policy is invalid.
        return Response("globalThis.PROMPTSHIELD_FIELDS = null;",media_type="application/javascript")

