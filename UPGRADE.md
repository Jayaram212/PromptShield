# PromptShield 2.0

## Run a demonstration

Open the public homepage and click **Try live demo**. Edit one of the fictional snippets and switch to **Masked**. **Open scanner** enters the guest workspace without an account. Select **Live scan** to control automatic detection. Use **Review matches** to filter by type, inspect individual lines and tick off reviewed items. The **Hide source** control conceals the original editor and file name. Inspect the masked output before screen sharing.

For a useful test, load **examples/service.env.example**. It has four default matches. Add the field name **TENANT_ID** in Rules and rescan for a fifth. Copy a masked snippet, then use **Restore a reply** on the same scan to fill its placeholders locally. Never restore text from an unrelated scan. New scans may reuse label numbers. Closing the reply window discards its contents. A downloaded copy cannot restore values after you close or edit the original scan.

Use **Batch** for up to 20 UTF-8 files totaling 2 MB. Per-file limits are 100,000 UTF-16 code units, 4,000 lines and 1,500 merged findings. One invalid file stops the batch. The original file order determines the numbers in the ZIP. Outputs are discussion copies and can contain missed secrets. Do not execute a masked file.

## Security overview and privacy

The dashboard uses local, profile-specific counters for seven calendar days. Explicit scans, manual masking actions, single-file imports and batch files count. Keystrokes and previews do not. One file scanned twice counts twice. The Overview switch pauses new recording. Clear activity removes stored totals. The browser may remove data or block local storage. Counts do not sync between devices.

The scanner never uploads snippets. A copy attempt in its source editor stops if a detected value is selected or the text has not been scanned. This control has no authority over the OS clipboard, other apps or browser extensions. Screen sharing and clipboard history can still expose text. A review JSON contains line numbers, types, flags and review status. It excludes snippets and file names. Activity exports contain counts and dates.

Input risk is a heuristic. The strongest type sets the base score. Private keys score 95, passwords, API keys, URL credentials and tokens score 85, and payment card patterns score 80. These matches count as critical. Suspicious instructions and high-entropy candidates score 65. Custom fields score 60, manual masks 50, postal addresses 45, phones and customer IDs 40, emails 35 and IP addresses 20. Add 5 per additional flag, up to 15, with a maximum total of 100. The result is neither a probability nor a safety guarantee.

Detection uses patterns. Possible false positives include random IDs and version numbers. Encoded or split values, international addresses, unusual delimiters and unsupported formats can slip through. Card checks use Luhn, which does not verify an account. Instruction checks flag a few English phrases. The flagged instructions remain visible. Remove untrusted instructions manually. Rotate exposed credentials through the issuer.

## Hosted access and team policies

Vercel serves the homepage at / and the public scanner at /guest/. Customer sessions use /signin and /scanner. The owner uses /owner. Use a verified customer account to receive assigned team rules. Guests cannot read member or owner policies. Guest mode is optional and cannot enforce organizational policy on people using it.

A single optional workspace is configured by the site owner in Vercel Production. Set PROMPTSHIELD_TEAM to one JSON object like the example below. Substitute verified Firebase user IDs from Authentication, Users. Enter only field names in fields.

    {"name":"Platform","members":["replace-with-a-firebase-uid"],"fields":["TENANT_ID","ORG_REFERENCE"]}

Redeploy and reload the signed-in scanner. Members and the owner see the workspace name and managed fields under Rules. User IDs stay on the server. Other accounts keep their own rules. Team policy changes require a deployment. There is no central scan-history database. Invalid configuration prevents workspace scanning until corrected.

Keep existing FIREBASE_PROJECT_ID and FIREBASE_WEB_API_KEY settings. Keep the owner setting private. Generate a new owner password with py -m backend.vercel_owner if an old value was exposed. Replace PROMPTSHIELD_OWNER in Vercel and redeploy. Do not commit credentials to Git.

## Public homepage and search

Set PROMPTSHIELD_PUBLIC_DOMAIN to the production hostname only if the automatic Vercel hostname differs. Leave system environment variables enabled and redeploy. Only the matching production root requests indexing. Check robots.txt and sitemap.xml on that host. Optional GOOGLE_SITE_VERIFICATION accepts the content token from Google Search Console. Submit the sitemap there. Search engines choose whether and when to index a site.

## Rebuild and verify

Use Node 20 or later and Python 3.12 with requirements-test.txt installed.

    node tools/build_homepage.cjs
    python tools/pack_extension.py
    python tools/build_preview.py
    node --test tests/engine.test.cjs tests/review.test.cjs tests/interface.test.cjs
    python -m unittest discover -s tests

Use app:app for the hosted Vercel entry point. The optional local Python policy server in backend.app is a separate setup. The generated out directory is for the static offline preview. Leave it out of Vercel and Git.
