# PromptShield customer accounts

Customers can create an account, confirm their email, sign in, request a new verification link, reset a password, and sign out. Any verified email account in **this Firebase project** can enter the scanner. Customer registration cannot create or modify an owner account.

Both sign-in screens show **Sign up** with a person-plus icon and **Forgot password?** with a key icon. These links apply to customer accounts. If customer access is paused, **Setup details for the site owner** identifies missing or incorrectly formatted setting names. Values are never shown. Customer pages cannot collect passwords or send email while the provider is unavailable.

## 1. Create the email provider

1. Open the [Firebase console](https://console.firebase.google.com/) in your own Google account. Choose **Create a project** and use a dedicated project for PromptShield. Analytics and billing are unnecessary for this setup. Check Firebase quotas before inviting customers.
2. Select **Build → Authentication → Get started → Sign-in method**. Enable **Email/Password** and save. The separate email link sign-in option can stay off.
3. In **Project settings → General → Your apps**, select **Add app → Web** (the angle brackets), enter a nickname, and register it. Skip Firebase Hosting. Vercel already hosts the application.
4. Look in the web app's **SDK setup and configuration → Config**. Find the values of `projectId` and `apiKey`. Both must come from that same app. Keep configuration out of chat and Git. This app needs no administrator key or service-account file.
5. Under **Authentication → Settings → Authorized domains**, add `promptshield-beige.vercel.app` if absent. Leave Firebase's default verification and password reset action handlers enabled. Review the sender details in **Templates**.

## 2. Connect Vercel

In [PromptShield environment variables](https://vercel.com/alien-7141/promptshield/settings/environment-variables), add the following two entries for **Production**. Copy only the values inside the quotes. Omit enclosing quotes, property names and commas.

| Vercel name | From Firebase web configuration |
| --- | --- |
| FIREBASE_PROJECT_ID | projectId |
| FIREBASE_WEB_API_KEY | apiKey |

A Firebase web key identifies the app. Keep it restricted to this project's required APIs, including Identity Toolkit. Authentication requests originate on your Vercel server, so an HTTP referrer requirement on this key will prevent them from working.

The existing `PROMPTSHIELD_OWNER` setting is optional for customer access. A valid owner setting adds a separate **Owner sign-in** link at `/owner`. Rotate any previously shared owner setting with a fresh password before use, or remove the setting if you only need customer accounts. Keep owner settings sensitive. A customer using the same email gets no owner privileges.

## 3. Publish the code

If you downloaded the Windows update, extract the ZIP into Downloads and run **Install.cmd** there. Keep your existing project in `D:\PromptShield`. The installer checks files and asks before publishing. Enter **PUBLISH** only when ready to commit the update to the connected GitHub repository. It never asks for an email password or a Firebase key. If run without publishing, the files are still installed locally.

Vercel builds the new commit using the FastAPI preset, repository root and `app:app`. If you changed an environment variable after the build, go to **Deployments**, open the latest Production deployment and choose **Redeploy**. An existing deployment keeps the variables it started with.

## 4. Verify with your own email

1. In a private window, open [customer sign-in](https://promptshield-beige.vercel.app/signin) and choose **Sign up**. Choose a new password with 12 to 128 characters.
2. Try signing in before opening the email. The scanner should stay locked.
3. Open the verification email you requested, follow its Firebase link and return to [Sign in](https://promptshield-beige.vercel.app/signin). Use the same email and password. Scan a built-in example and sign out.
4. Confirm that a new private window shows the sign-in page. Check **Forgot password?** and use the reset email only if you want to change the password.
5. In Firebase, use **Authentication → Users** to see registered customers or disable an account.

## If something goes wrong

- **The owner form has no customer icons.** This is an older build. Check that Production is using the latest commit from main and serves promptshield-beige.vercel.app. The earlier GitHub About link to the gray domain is stale.
- **Customer accounts paused.** Open **Setup details for the site owner**. Replace each flagged value in Vercel Production, save, and redeploy. The parser also accepts a single quoted value or one matching Firebase Config property line in each field. Never paste a whole configuration object into either field.
- **Owner password lost or exposed.** Run `py -m backend.vercel_owner` in the Windows project directory. Use a fresh password. Replace the Production `PROMPTSHIELD_OWNER` value with only the new private output line beginning with `v1.` and redeploy. Customer reset emails cannot change this credential.
- **All accounts paused.** Neither a complete customer configuration nor a valid owner login was detected. Check both Firebase values. The project ID is a lowercase string, not the numeric project number.
- **No email arrived.** Check the spam folder and the project email quotas. Click **Resend verification** and enter the original email and password. If the account already exists, sign in or request a reset. The app avoids disclosing whether a stranger's email is registered.
- **Requests fail.** Check that Email/Password is enabled, the project ID and key match, and key restrictions allow the Identity Toolkit API. Keep fresh authentication settings in Production and redeploy. Share only error messages with sensitive values removed.
- **Local development.** `backend.app:app` is the original offline development server. The Vercel app is `app:app`. Use HTTPS for hosted account forms and secure cookies. Run automated tests with Python 3.12, install `requirements-test.txt`, then run `python -m unittest discover -s tests` and `node --test tests/engine.test.cjs`.

## Privacy and operating limits

The server forwards registration and sign-in credentials over TLS to Firebase Authentication. It does not save submitted passwords, refresh tokens, or scanned text. Email delivery and account records are managed by Firebase. Google ID tokens are validated on the server against Google's public certificates, the project, expiry, provider and email verification. The HTTP-only secure cookie lasts up to one hour. Sign-out removes the cookie from this browser. A disabled account is checked again when opening the scanner. Already loaded offline content cannot be recalled.

Theme, rules and aggregate counts are separated by account in the browser's local storage. They do not sync between devices. People with access to the same browser profile can inspect local storage. Use separate browser profiles on shared computers. Earlier offline settings remain on the device. The offline tool and extension still work separately.

Before opening registration to a large audience, review [Firebase quotas](https://firebase.google.com/docs/auth/limits), enable email enumeration protection and configure Vercel Firewall rate limits on the sign-up, sign-in, resend and reset endpoints. In-process throttling covers a single Vercel instance. No real customer email is sent by the automated tests.
