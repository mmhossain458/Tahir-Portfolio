# Login recovery patch — update existing live VPS without losing scores

The current live site was responding at tahirportfolio.com and its Google authorization redirect used the correct callback URL. The exact callback failure requires private server logs; do not share tokens, credentials or callback URLs containing authorization codes.

1. Keep the existing database and .env. Do not run docker compose down -v, create a replacement database, or overwrite credentials.
2. Back up the deployed application code and PostgreSQL database. Identify the active directory and Compose project. If you used the previous Nginx guide, this is normally /srv/tahir-vf-accounts with project tahir-accounts-prod and compose.nginx.yaml. If different, use the actual deployed directory/project.
3. From the new ZIP, copy backend/accounts.py and backend/schema.sql into the existing backend directory, and site/login.html and site/profile.html into the existing site directory. Keep a copy of the old files. For a custom deployment, follow its existing release process; don't start a second database.
4. With the previous Nginx/Docker deployment:

       cd /srv/tahir-vf-accounts
       docker compose -p tahir-accounts-prod -f compose.nginx.yaml up -d --build --no-deps api
       curl -fsS https://tahirportfolio.com/api/health
       curl -fsS https://tahirportfolio.com/auth/status

   The migration adds local_accounts if it does not exist; it does not delete existing users or scores. The site's bind-mounted login page is updated by copying the files.
5. Open https://tahirportfolio.com/ in an incognito window. Test Google sign-in, then create a separate player account using a unique password. Test sign-out, wrong password, re-login and a game score. Confirm the same rank is saved after signing back in.
6. If Google fails again, inspect private API logs (only failure categories are intentionally logged by the new handler):

       docker compose -p tahir-accounts-prod -f compose.nginx.yaml logs --tail=100 api

   Check Google OAuth Client ID + Secret, account eligibility, and callback https://tahirportfolio.com/auth/callback in Google Cloud. Raw web server access logs may include callback query strings, so never share them. If the deployment fails, restore backed-up code and rebuild the API. Keep the database volume.

The separate username/password account has no Google photo or verified email or automated password reset. Do not use a visitor's real Google password as a portfolio password.
