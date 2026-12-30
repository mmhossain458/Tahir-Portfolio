# Repair Google Sign-In on the current VPS

The live home page and database health check responded successfully, and /auth/google pointed to Google with the correct callback https://tahirportfolio.com/auth/callback and PKCE S256. The reported error happens when Google rejects the token exchange. The specific rejection needs a safe error code from the active server. No code can bypass Google's OAuth credential checks.

## 1. Check Google Cloud settings (owner only)

Open https://console.cloud.google.com/auth/clients. Select the OAuth client used by the portfolio. It must be a **Web application**, not a desktop app, and include this exact authorized redirect URI:

    https://tahirportfolio.com/auth/callback

Confirm the OAuth consent screen allows your Google account. If you have multiple OAuth clients, the client ID and client secret must come from the **same client**. If the secret is wrong, use a new valid client secret from that client. Do not send it to anyone in chat.

## 2. Update the existing deployment

Back up the application. Copy backend/accounts.py and site/login.html from this ZIP into the existing deployed directories. Keep the existing database and .env. If you have an older version than Nickname Login, follow deploy/OPTIONAL-LOGIN-UPDATE.md to update the full set of files and database migration.

If you followed the previous VPS guide:

    cd /srv/tahir-vf-accounts
    python3 deploy/configure-google.py

Choose prod and confirm READY. Enter the correct client ID and matching secret privately. Rebuild/recreate only the API:

    docker compose -p tahir-accounts-prod -f compose.nginx.yaml up -d --build --force-recreate --no-deps api

Use the actual deployment directory/project if different from the example. Never delete the DB volume. No change to your existing users or rankings is required.

## 3. Verify and diagnose

Open a fresh Chrome tab (or incognito), go to https://tahirportfolio.com/login.html and try Continue with Google once. If it fails, read only the sanitized error lines:

    docker compose -p tahir-accounts-prod -f compose.nginx.yaml logs --since=10m api 2>&1 | grep -E 'Google token endpoint HTTP [0-9]+; OAuth error=|Google sign-in failed: [a-z-]+$'

Interpret:
- invalid_client: check matching client ID/secret, correct Web application client.
- invalid_grant: start a new login, check retry/replay and callback consistency; authorization codes are single-use.
- redirect_uri_mismatch: check the registered exact callback and PUBLIC_ORIGIN.
- invalid_request: review the OAuth request construction.
- unauthorized_client/deleted_client: review whether the OAuth client is active and authorized.
- unknown: review provider/server configuration with your administrator, without exposing raw authorization responses.

Never share the .env, client secret, raw logs with authorization codes, or Google password. Report only the sanitized OAuth error identifier. In the meantime, guest play and email/password login remain independent and available.
