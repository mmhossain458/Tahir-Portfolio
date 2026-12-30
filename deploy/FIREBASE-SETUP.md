# Firebase Authentication for Tahir Portfolio
The portfolio stays on **tahirportfolio.com** (existing Nginx VPS), with PostgreSQL scores and the original six projects, video, FormSubmit, guest play, and visible circular account icon. Firebase handles Google and email/password identity and password reset; the VPS verifies Firebase tokens and issues its own HttpOnly player session. No Firebase service-account key or Google OAuth client secret is needed for this new sign-in path.

## A. Set up your Firebase project
1. Open https://console.firebase.google.com/ and sign in with the account that owns the portfolio. Create/select your Firebase project. You may select a Google Cloud project already owned by you; do not choose an unrelated company's project.
2. Open **Authentication → Get started → Sign-in method**. Enable **Google** (select your project's support email) and **Email/Password**. For the latter, enable normal email/password, not just email-link sign-in. Consider enabling email enumeration protection. Configure a password policy appropriate for your players; the portfolio signup requires at least 8 characters and recommends 15+.
3. In **Authentication → Settings → Authorized domains** add `tahirportfolio.com` (no https or path). For local stage testing, authorize `127.0.0.1` if Firebase accepts it for your test environment, or use your authorized staging domain.
4. Under Project settings → General → Your apps, register a Web app (the </> icon). Do **not** choose Firebase Hosting unless you actually want to change your VPS setup. Copy the web configuration fields `apiKey`, `authDomain`, `projectId`, `appId`. The standard Firebase auth domain is usually PROJECT_ID.firebaseapp.com. Keep the Firebase-provided value. These public web app identifiers are not your private OAuth client secret.
5. No service-account JSON is required. Don't post service-account keys, passwords, private client secrets or ID tokens in chat or Git.

## B. Update your existing VPS
1. Back up your application and PostgreSQL database. Keep the live .env and existing data volume. Do not create a replacement DB or run docker compose down -v.
2. Copy the new backend/, site/, deploy/, and the Compose files from the ZIP to your existing deployment (not your .env). For the earlier Nginx stack the working directory was normally /srv/tahir-vf-accounts and project tahir-accounts-prod. Use the actual directory/project if different.
3. On the VPS run:

       cd /srv/tahir-vf-accounts
       python3 deploy/configure-firebase.py

   Paste the 4 **web configuration** values when prompted. They are saved to the existing private .env without replacing the PostgreSQL settings.
4. Rebuild/recreate the existing API and gateway:

       docker compose -p tahir-accounts-prod -f compose.nginx.yaml up -d --build --force-recreate --no-deps api
       docker compose -p tahir-accounts-prod -f compose.nginx.yaml up -d --force-recreate --no-deps gateway
       curl -fsS https://tahirportfolio.com/api/health
       curl -fsS https://tahirportfolio.com/auth/status

   Expect firebase_configured=true. For a different Compose project, use that deployment's real project, file and service names. Test stage first when possible.
5. Open https://tahirportfolio.com in a fresh Chrome tab. The portfolio must open without requiring login. Click the top-right circle, then Sign in. Test Google popup and email registration. Verify the email through Firebase, sign in again, choose a nickname and save a score. Use Forgot password to test recovery with your own account. Sign out and verify guest scores are rejected.
6. If Google shows unauthorized-domain, check Step A3. If it says provider not enabled, check Step A2. The old VPS OAuth exchange is not used by the Firebase sign-in button.

## Existing users and migration
Existing ranks and scores remain in the original database. Firebase Google sign-in may match the prior verified Google user by Google's stable provider subject, never by email alone. Existing legacy username/email/password accounts continue using the "older Tahir player account" option to retain scores; they are not automatically merged with a newly created Firebase account. New Firebase email/password accounts must verify ownership before they can rank. New accounts choose a nickname. Do not delete the old database.

The backend checks the Firebase token's signature, exact project ID/audience, issuer, subject, provider, recent authentication and verified email using Google's published Firebase signing certificates. It then issues an HttpOnly secure cookie with a hashed session stored in PostgreSQL: a session cookie with a one-day server expiry by default, or a seven-day persistent cookie when the player explicitly chooses Keep me signed in. It does not perform immediate Firebase revocation checks on already-issued portfolio sessions; an administrator can invalidate the corresponding server-side session, and a normal sign-out deletes it. Client-reported gameplay scores still aren't cheat-proof. The Firebase browser SDK requires network access. Real Firebase authentication has not been completed in this development environment because the owner must enable providers and configure the project.
