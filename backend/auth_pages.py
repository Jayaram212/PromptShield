"""Small server-rendered account pages. No analytics, third-party scripts or inline handlers."""
from html import escape

from fastapi.responses import HTMLResponse

VIEWS = {
    "/signin": ("Welcome back", "Sign in to open your code scanner.", "Sign in"),
    "/owner": ("Owner sign-in", "Use your private PromptShield owner credentials.", "Sign in"),
    "/signup": ("Create your account", "We’ll email you a link to verify your address.", "Create account"),
    "/forgot-password": ("Reset your password", "Enter the email you use for PromptShield.", "Send reset link"),
    "/resend-verification": ("Verify your email", "Enter your credentials to request a new link. If you’ve already verified, you’ll sign in.", "Continue"),
    "/check-email": ("Check your inbox", "For a new or unverified account, open the verification link in your email. Then return here to sign in.", None),
    "/reset-sent": ("Check your inbox", "If an account matches your email, you’ll receive a password reset link. Check your spam folder too.", None),
    "/setup": ("Sign-in is paused", "Your scanner is locked until the site owner finishes setting up accounts. Please try again later.", None),
}

EYE = """<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/><path class="slash" d="M3 3l18 18"/></svg>"""
ARROW = """<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M4 12h16m-7-7 7 7-7 7"/></svg>"""
MAIL = """<svg class="mail" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><rect x="2" y="4" width="20" height="16" rx="3"/><path d="m3 6 9 7 9-7"/></svg>"""
ILLUSTRATION = """<aside aria-label="How PromptShield works">
<div class="message"><h2>Share your code.<br><em>Keep secrets private.</em></h2>
<p>Spot and mask sensitive values before sharing snippets with AI tools.</p></div>
<div class="editor" aria-label="Example of a masked configuration file">
<div class="tab"><i></i><i></i><i></i><b>service.env</b></div>
<div class="code"><div><small>1</small>APP_ENV=<span>production</span></div>
<div><small>2</small>DB_PORT=<span>5432</span></div>
<div><small>3</small>API_KEY=<mark>[API_KEY_1]</mark></div>
<div><small>4</small>EMAIL=<mark>[EMAIL_1]</mark></div></div>
<div class="outcome"><span>✓</span> 2 sensitive values masked</div></div>
</aside>"""


def _password(confirm=False, signup=False, reset=False):
    name = "confirm" if confirm else "password"
    label = "Confirm password" if confirm else "Password"
    auto = "new-password" if signup else "current-password"
    length = 'minlength="12" maxlength="128"' if signup else 'maxlength="200"'
    forgot = '<a href="/forgot-password">Forgot password?</a>' if reset else ""
    help_text = '<small id="tip">Use at least 12 characters.</small>' if signup and not confirm else ""
    hint = 'aria-describedby="tip"' if help_text else ""
    return f"""<div class="field"><div class="row"><label for="{name}">{label}</label>{forgot}</div>
<div class="secret"><input name="{name}" id="{name}" type="password" autocomplete="{auto}" {length} {hint} required>
<button type="button" class="peek" aria-controls="{name}" aria-label="Show {label.lower()}" hidden>{EYE}</button></div>{help_text}</div>"""


def render(view, customers, owner, error="", status=200):
    title, subtitle, action = VIEWS[view]
    signup = view == "/signup"
    where = "/_owner/login" if view == "/owner" else view
    notice = f'<p role="alert">{escape(error)}</p>' if error else ""
    fields = ""
    if action:
        fields = """<div class="field"><label for="email">Email address</label>
<input type="email" id="email" name="email" autocomplete="username" spellcheck="false" autocapitalize="none" placeholder="you@company.com" maxlength="254" required></div>"""
        if view != "/forgot-password":
            fields += _password(signup=signup, reset=view == "/signin")
        if signup:
            fields += _password(True, True)
        body = f'<form method="post" action="{where}">{fields}<button class="primary" type="submit">{action} {ARROW}</button></form>'
    elif view == "/setup":
        body = '<a class="primary" href="/">Try again</a>'
    else:
        body = '<a class="primary" href="/signin">Back to sign in</a>'
    alternate = ""
    if view == "/signin":
        alternate = 'New to PromptShield? <a href="/signup">Create account</a>'
    elif signup:
        alternate = 'Already registered? <a href="/signin">Sign in</a>'
    elif view in {"/forgot-password", "/resend-verification"}:
        alternate = '<a href="/signin">Back to sign in</a>'
    elif view == "/check-email":
        alternate = 'No email? <a href="/resend-verification">Resend verification</a>'
    elif view == "/owner" and customers:
        alternate = '<a href="/signin">Customer sign-in</a>'
    corner = '<a class="owner" href="/owner">Owner sign-in</a>' if customers and owner and view != "/owner" else ""
    emblem = MAIL if view in {"/check-email", "/reset-sent"} else ""
    return HTMLResponse(f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} · PromptShield</title>
<link rel="icon" href="/auth-assets/brand.svg">
<link rel="stylesheet" href="/auth-assets/access.css">
<script src="/auth-assets/access.js" defer></script></head>
<body><header><a href="/" class="brand"><img src="/auth-assets/brand.svg" width="32" height="35" alt="">PromptShield</a>{corner}</header>
<main>{ILLUSTRATION}
<section aria-labelledby="heading"><div class="panel">{emblem}<h1 id="heading">{escape(title)}</h1>
<p class="sub">{escape(subtitle)}</p>{notice}{body}
<div class="other">{alternate}</div></div></section></main>
<footer><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><rect x="4" y="10" width="16" height="11" rx="3"/><path d="M7 10V7a5 5 0 0 1 10 0v3m-5 4v3"/></svg>
Code is scanned locally in your browser.</footer></body></html>""", status_code=status)
