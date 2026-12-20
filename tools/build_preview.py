"""Publish the real scanner and landing page statically. Customer actions go to the Vercel account service."""
from pathlib import Path
import shutil
root=Path(__file__).resolve().parents[1]
dist=root/'dist'
out=root/'out'
out.mkdir(exist_ok=True)
web=root/'backend'
# Offline-friendly links. Keep the scanner behind the Site's own access policy.
host='https://promptshield-beige.vercel.app'
markup=(web/'homepage.html').read_text('utf-8')
markup=markup.replace('href="/guest/"','href="guest/index.html"')
markup=markup.replace('"/homepage.','"homepage.').replace('"/auth-assets/','"auth-assets/').replace('"/guest/engine.js"','"guest/engine.js"')
markup=markup.replace('No login needed. Your code stays in your browser.', 'No customer account needed. Scans run locally.')
markup=markup.replace('<!-- public metadata -->','''<meta name="robots" content="noindex,noarchive">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; object-src 'none'; connect-src 'none'; base-uri 'none'; form-action 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:">
<meta name="referrer" content="no-referrer">''')
for path in ('/signin','/signup','/forgot-password','/owner'):
    markup=markup.replace('href="'+path+'"','href="'+host+path+'"')
markup=markup.replace('href="'+host+'/signin" class="login">Sign in','href="'+host+'/signin" class="login">Customer sign-in')
markup=markup.replace('The website uses the network for page loads and account access.', 'Customer account links open the Vercel site. The scanner works offline after download.')
(out/'index.html').write_text(markup,'utf-8')
shutil.copyfile(web/'homepage.js',out/'homepage.js')
(out/'homepage.css').write_text((web/'homepage.css').read_text('utf-8').replace("'/auth-assets/","'auth-assets/"),'utf-8')
(out/'auth-assets').mkdir(exist_ok=True)
for alias,disk in {'sans.ttf':'DMSans_400Regular.ttf','bold.ttf':'DMSans_700Bold.ttf','mono.ttf':'DMMono_400Regular.ttf','brand.svg':'brand.svg'}.items():
    shutil.copyfile(dist/'assets'/disk,out/'auth-assets'/alias)
guest=out/'guest'
shutil.copytree(dist,guest,dirs_exist_ok=True)
scan=(guest/'index.html').read_text('utf-8').replace('href="#scanner"><img','href="../index.html"><img',1)
(guest/'index.html').write_text(scan,'utf-8')
