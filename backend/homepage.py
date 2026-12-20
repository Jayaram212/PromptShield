"""Public product page only. Account pages and the scanner stay in accounts.py."""
from html import escape
import os
from pathlib import Path
import re

from fastapi.responses import HTMLResponse, PlainTextResponse, Response

BASE = Path(__file__).parent
DOCUMENT = (BASE / "homepage.html").read_text(encoding="utf-8")
STYLES = (BASE / "homepage.css").read_bytes()
SCRIPT = (BASE / "homepage.js").read_bytes()
ROUTES = {"/homepage.js", "/", "/homepage.css", "/robots.txt", "/sitemap.xml"}
ORIGINAL_HOST = "promptshield-beige.vercel.app"
DOMAIN = re.compile(r"(?=.{1,253}\Z)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}")


def public_origin(request):
    """Trust only a named production domain, never host/forwarding input alone."""
    if os.getenv("VERCEL_ENV") != "production" or os.getenv("VERCEL_TARGET_ENV", "production") != "production":
        return None
    # The explicit setting wins if there are multiple active production aliases.
    primary = (os.getenv("PROMPTSHIELD_PUBLIC_DOMAIN", "").strip()
               or os.getenv("VERCEL_PROJECT_PRODUCTION_URL", "").strip()
               or ORIGINAL_HOST).lower()
    if not DOMAIN.fullmatch(primary):
        return None
    if request.headers.getlist("host") not in ([primary], [primary + ":443"]):
        return None
    return "https://" + primary


def public_response(request):
    path = request.url.path
    if path == "/homepage.js":
        return Response(SCRIPT, media_type="application/javascript")
    if path == "/homepage.css":
        return Response(STYLES, media_type="text/css")
    origin = public_origin(request)
    if path == "/robots.txt":
        if not origin:
            return PlainTextResponse("User-agent: *\nDisallow: /\n")
        # Crawlers must be able to read noindex on public authentication pages.
        return PlainTextResponse(f"User-agent: *\nAllow: /\nSitemap: {origin}/sitemap.xml\n")
    if path == "/sitemap.xml":
        if not origin:
            return PlainTextResponse("No public sitemap for this host.", 404)
        return Response(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            f'<url><loc>{origin}/</loc></url></urlset>', media_type="application/xml")
    if path != "/":
        return PlainTextResponse("Page not found.", 404)
    tags = ""
    if origin:
        tags = (f'<link rel="canonical" href="{origin}/">\n'
                f'<meta property="og:url" content="{origin}/">')
        verification = os.getenv("GOOGLE_SITE_VERIFICATION", "").strip()
        if re.fullmatch(r"[A-Za-z0-9_-]{10,200}", verification):
            tags += f'\n<meta name="google-site-verification" content="{escape(verification)}">'
    html = DOCUMENT.replace("<!-- public metadata -->", tags)
    # Even signed-in visitors get only public copy here. Never include scanner HTML.
    response = HTMLResponse(html)
    if origin and not request.url.query:
        response.headers["X-Robots-Tag"] = "index, follow"
    return response
