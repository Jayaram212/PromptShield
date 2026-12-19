"""Serve a local UI and read-only field names. Source code never reaches an API."""
import json
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles

from backend.policy import fields

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
web = Path(__file__).resolve().parents[1] / "dist"


@app.middleware("http")
async def harden(request: Request, call_next):
    if request.method not in {"GET","HEAD"}:
        return Response(status_code=405, headers={"Allow":"GET, HEAD"})
    response = await call_next(request)
    response.headers.update({
        "Content-Security-Policy": "default-src 'self'; object-src 'none'; connect-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
        "Referrer-Policy": "no-referrer",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "no-store",
    })
    return response


@app.get("/api/health")
def health():
    return {"status":"ok","managed_fields":len(fields())}


@app.get("/policy.js")
def policy():
    return Response("globalThis.PROMPTSHIELD_FIELDS = " + json.dumps(fields()) + ";",
                    media_type="application/javascript")


app.mount("/", StaticFiles(directory=web, html=True), name="ui")
