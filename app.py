"""Vercel ASGI entry point. The local SQLite service remains in backend.app."""
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles

from backend import vercel_owner

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
web = Path(__file__).resolve().parent / "dist"


@app.middleware("http")
async def private_scanner(request: Request, call_next):
    response = await vercel_owner.dispatch(request, call_next, web)
    response.headers.update({
        "Content-Security-Policy": (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "object-src 'none'; connect-src 'none'; base-uri 'none'; "
            "form-action 'self'; frame-ancestors 'none'"
        ),
        "Referrer-Policy": "same-origin",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
        "X-Content-Type-Options": "nosniff",
        "X-Robots-Tag": "noindex, noarchive",
        "Cache-Control": "private, no-store",
        "Vercel-CDN-Cache-Control": "no-store",
    })
    return response


# Check assets after login so missing files never crash function startup.
app.mount("/", StaticFiles(directory=web, html=True, check_dir=False), name="ui")
