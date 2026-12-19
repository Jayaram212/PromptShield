# PromptShield

For hosted email registration, verification, password reset and the independent owner login, see [Customer setup](CUSTOMER-SETUP.md).

A developer copies a few lines of configuration into an AI assistant to troubleshoot a failed request. A password, email address and internal IP are easy to overlook. PromptShield marks likely matches locally and prepares a masked draft for review.

## First run

1. Extract the entire project folder. Open **dist/index.html** in a recent Chrome or Edge browser. Keep its adjacent scripts, assets and styles together. No installation is needed for this mode.
2. Inspect the built-in environmental configuration example. Its four highlighted values become four placeholders. The port and application settings stay readable.
3. Paste your own **fictional** input or use **Import file**. Files and examples receive a preview immediately. After editing, select **Scan code** or use Ctrl / Cmd + Enter. Old output becomes unavailable as soon as a draft changes.
4. Pick a finding to locate it. Click again to cycle through the same type. **Show details** lists the line and replacement for each match.
5. Select any missed text in the source and choose **Mask selection**. This replaces every exact occurrence. Manual masks reset when you edit or replace the source.
6. Review the whole draft. Copy the output or download the text. Always use the original for execution. Clear the source when finished.

## Two-minute demo

- Import **examples/service.env.example**. Four matches should appear. The project identifier remains readable.
- Open **Rules**, add the field name `TENANT_ID`, return to **Scanner** and scan again. There should be five matches, including `TENANT_ID=[CUSTOM_1]`. Only supply a field name, never the real value.
- Import **examples/client.py** and confirm replacement. Both addresses receive the same label. Select `attempts` and mask it manually.
- Open **Activity** to review daily counts. The last seven calendar days are shown. Counts include explicit scans and manual mask actions. Loading an example or importing a file alone does not change the counts. Clear the activity to reset them.

## Chrome extension

The prebuilt **dist/promptshield-extension.zip** contains all assets, the same scanner and a Manifest V3 toolbar action. Unzip it. If your organization permits unpacked extensions, enable Developer mode at `chrome://extensions`, choose **Load unpacked** and select the directory containing `manifest.json`. Click the toolbar icon to open the scanner in a separate tab. It does not read web pages or monitor your clipboard. It has its own settings and counts.

To rebuild after a change, run `python tools/pack_extension.py`. This packages the static policy from **dist/policy.js**. The extension does not fetch the self-hosted database policy.

## Command line

Use Node.js 20 or newer. No npm install is needed.

```sh
node cli.cjs examples/service.env.example
node cli.cjs --field TENANT_ID examples/service.env.example
node cli.cjs --check examples/client.py
```

Supply one file or standard input. With no flags, masked text goes to stdout and a review reminder goes to stderr. The `--check` option emits only JSON counts. Its exit codes are 0 for no match, 1 for matches and 2 for an input or configuration error. Avoid redirecting output to the input path.

## Optional self-hosted deployment

The web app uses browser-native JavaScript and local fonts so it can run offline. The private site and offline folder use static rules. The optional Python service serves the same assets with a read-only field-name policy backed by SQLite or PostgreSQL. It exposes no scan endpoint. Only a server operator can change managed fields.

### Python and SQLite

Use Python 3.12 in a virtual environment. Windows users can use `.venv\Scripts\activate` instead of the shell activation command below.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m backend.policy add TENANT_ID
python -m backend.policy list
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8080 --no-access-log
```

Open [the local scanner](http://127.0.0.1:8080) and refresh after policy changes. Use `python -m backend.policy remove TENANT_ID` from the same project directory to remove the managed rule. The SQLite file defaults to **policy.sqlite3**. Set `POLICY_DB` for a different path. **GET /api/health** returns a status and field count. **GET /policy.js** provides validated names for the browser.

### Docker Compose and PostgreSQL

Use Docker with Compose v2. The database is reachable only on the Compose network. The web port binds to loopback. Keep the password private and stable while reusing the database. In a POSIX shell, the following creates a random value on the first run if the local environment file is absent.

```sh
if [ ! -e .env ]; then
  (umask 077 && python -c 'import secrets; print("PG_PASSWORD=" + secrets.token_urlsafe(32))' > .env)
fi
docker compose up --build -d
docker compose exec web python -m backend.policy add TENANT_ID
docker compose exec web python -m backend.policy list
docker compose down
```

Open the loopback address before stopping the containers. The volume retains field names. For an existing PostgreSQL service, install **requirements-postgres.txt** and set `DATABASE_URL` in a trusted environment. Do not expose the self-hosted server to the public. Add access controls, TLS, operational monitoring and a security review before team use.

## How the scanner works

- **dist/engine.js** recognizes likely emails, phone numbers, IPv4, customer IDs, tokens, API keys, passwords, PEM private keys and connection URL credentials. It accepts custom field names and manual literal selections. It uses no user-supplied regular expressions.
- Intersecting matches are combined before replacement. An email inside a password cannot leave part of that password exposed. Repeated identical values within a type get the same placeholder for one scan. Existing placeholder numbers are reserved. Line breaks are retained in multiline replacements.
- **dist/app.js** runs the engine in memory, renders user content via text nodes, manages file import, selection, themes and clipboard actions, and stores aggregate counts. The page restricts network connections using a content security policy.
- **extension/** contains the Chrome manifest and toolbar handler. **cli.cjs** uses the browser engine under Node. **backend/** handles optional read-only policy distribution.

## Limits and privacy

This prototype helps review text. It cannot certify that the result is safe to share. Pattern matching can miss names, addresses, unlabeled or split secrets, uncommon formats, IPv6, encoded data and complex multiline values. Unusual delimiters can leave part of a value visible. It can also mask harmless content, including version strings that resemble IP addresses. It does not parse arbitrary languages, prevent outgoing network traffic from other apps or revoke exposed credentials.

Use fictional or authorized data. If a credential was already disclosed, follow your incident process and rotate it through the service owner. A mask does not undo a disclosure.

Each scan supports UTF-8 text up to 100,000 JavaScript code units, 4,000 lines and 1,500 findings. Very dense inputs may also reach an internal candidate cap. Up to 50 saved fields, 50 managed fields and 32 exact manual selections are supported. Local settings and statistics may be unavailable when browser storage is blocked. Counts are approximate if multiple tabs write simultaneously. Text and matched values are never intentionally written to storage. The browser, other extensions, screen sharing, clipboard history and downloaded files remain outside this protection. A hosted page still needs network access to load the app itself.

## Tests

```sh
node --test tests/engine.test.cjs
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests -v
```

The engine suite includes a 100-case synthetic matrix (25 scenarios with four variants each), regression checks and CLI tests. Server tests use a temporary SQLite database and an in-process FastAPI client. Synthetic results are functional checks, not a production accuracy estimate. Also verify keyboard navigation, narrow layouts, clipboard behavior, file upload and the extension on your target device.

## Credits

DM Sans and DM Mono are included under the SIL Open Font License. Lucide icons use ISC and MIT licenses. The license files are in **dist/assets**. The Chrome mark identifies browser compatibility. This is an independent developer project.
