# Update your current VPS: optional login and ranked accounts

This is the FULL Tahir Portfolio release. All six game links, original projects, ten tabs, video, theme, contact form, and existing player accounts/scores are retained.

## Behavior
- Everyone can visit and play games, including when Google is unavailable.
- The rankings can be viewed publicly, but anonymous scores are rejected by the server. A guest run does not become ranked when the player later signs in. Start a fresh game after signing in.
- Google login remains available. Alternatively create an account using an email address and a separate portfolio password (at least 8 characters; 15+ strongly recommended), or sign in with an existing player username. Local email ownership is not verified, and local accounts are not automatically linked to a Google identity. No automated password recovery yet.
- The games report their actual in-game metrics from the existing game code, and only a personal best can improve the rank. The client-side games are not fully anti-cheat verified.

## Existing Nginx/Docker deployment — preserve database
1. Back up the current website, code and PostgreSQL database. Keep the deployed .env and existing database volume. Do NOT create a replacement database, run down -v, or delete the existing volume.
2. Identify the actual deployed directory and Compose project. If you followed the prior deployment guide, it is normally /srv/tahir-vf-accounts and tahir-accounts-prod.
3. From the ZIP copy the changed backend/ files, site/ files, and deploy/Caddyfile.stage into the current deployment directory, keeping backups. Copy Caddyfile if you use the standalone public Caddy stack instead. Do not overwrite .env. The database migration adds an email_login field and unique index to the local accounts table, plus a nickname_confirmed flag (and creates missing tables); existing data is not deleted.
4. For the previous Nginx stack:

       cd /srv/tahir-vf-accounts
       docker compose -p tahir-accounts-prod -f compose.nginx.yaml up -d --build --no-deps api
       docker compose -p tahir-accounts-prod -f compose.nginx.yaml up -d --force-recreate --no-deps gateway
       curl -fsS https://tahirportfolio.com/api/health

   The gateway recreation is essential to apply the public-access rules. For a different deployment, use its actual Compose file, service names and project; don't start a new stack on occupied ports.
5. Open the live site in incognito. It should open immediately without a login page. Click Play on every game. Try the Leaderboard button as guest and confirm no score is saved. Create an email/password account or use Google, start a fresh game, save a personal best, sign out, and sign back in to confirm the same ranking.
6. If it fails, restore the prior code/config backup and rebuild the API/recreate the existing gateway. Do not discard the DB.

The original Google error was investigated: the server returned healthy and redirected to the expected Google authentication endpoint/callback, but a completed sign-in was not verified. Google failures now show useful messages and never prevent guest access. To diagnose Google itself, inspect the private API log categories and confirm matching OAuth credentials and consent in Google Cloud. Never share OAuth codes or secrets.

Use this guide, not the older LOGIN-UPDATE.md, for this release.

## Circular account menu
The homepage now shows a circular account icon in the top right next to the three-dot navigation. Guests can click it to sign in, create an account or continue playing; signed-in players see their Google picture (when available) or an initial, account management, leaderboards and sign out. If the optional-login release is already deployed, only site/index.html needs replacing for this interface update. Otherwise follow all steps above.

## Always-visible account circle and nickname
This version fixes the header to the top of the viewport and reserves its height, so the account circle stays visible while scrolling. New Google accounts must choose a nickname before they are allowed to submit ranked scores. New email accounts must enter a nickname when registering. Existing accounts keep their previously selected names and ranks. Local sign-in accepts existing password lengths, but new registration requires at least eight characters and rejects some common passwords; 15+ characters are recommended for password-only accounts. For this release, copy the updated backend and site files and rebuild the API so the new nickname database migration runs. Guest play is still unrestricted. Google login remains dependent on Google OAuth configuration and live provider testing.
