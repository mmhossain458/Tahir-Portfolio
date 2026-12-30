# Go live on the existing Nginx VPS — only after stage passes

The public URL answered from Nginx, so keep Nginx and existing HTTPS. The supplied compose.nginx.yaml is a separate production stack bound only to 127.0.0.1:18481. It does not compete with Nginx for ports 80/443 or use the stage database.

1. Back up the existing website, Nginx virtual host, and existing database. Review `sudo nginx -T` locally (do not share secrets or unrelated domains). Preserve any non-portfolio services. Identify any old portfolio aliases and /api/ routes that must not bypass the new gateway for API or private profile.
2. Upload the complete release to a new production directory, e.g. /srv/tahir-vf-accounts. Do not overwrite the working site.
3. In that directory create a private .env with a fresh randomly generated hex password (or review the existing DB migration plan first). For a new database:

       umask 077
       secret=$(openssl rand -hex 32)
       printf 'POSTGRES_PASSWORD=%s\nDATABASE_URL=postgresql://tahir:%s@db:5432/tahir\nCONTACT_TO=muhammadtahirhossain@gmail.com\n' "$secret" "$secret" > .env
       unset secret
       python3 deploy/configure-google.py

   Select prod only after stage tests pass. The script privately prompts for Google OAuth credentials. Do not share these credentials through chat or Git.
4. Start the separate stack:

       docker compose -p tahir-accounts-prod -f compose.nginx.yaml up -d --build
       curl -fsS http://127.0.0.1:18481/api/health
       curl -fsS http://127.0.0.1:18481/auth/status

   Confirm configured=true. Check that the OAuth redirect uses https://tahirportfolio.com/auth/callback. Verify that the homepage and games are public, the private profile is protected, and anonymous score submissions are rejected. At this point the existing live site is unchanged.
5. With the VPS administrator, back up the specific active HTTPS virtual host configuration and replace its portfolio routing (including old static aliases and API locations that could bypass login) with the following **example** inside that existing server block. Preserve the existing TLS, domain and unrelated service rules. Do not blindly paste into an unknown config.

       location / {
           proxy_pass http://127.0.0.1:18481;
           proxy_http_version 1.1;
           proxy_set_header Host $host;
           proxy_set_header X-Real-IP $remote_addr;
           proxy_set_header X-Forwarded-For $remote_addr;
           proxy_set_header X-Forwarded-Proto $scheme;
           proxy_redirect off;
       }

   Do not use a blanket redirect to an unsecured URL. The gateway itself enforces authentication for the private profile; an old more-specific Nginx location must not continue exposing the private profile or bypassing the API. Preserve required certificate challenge routes.
6. Run `sudo nginx -t`; only on success run `sudo systemctl reload nginx`. Run `python3 deploy/check-live.py` and then test a real Google account in the browser, all six games, and a real contact message.
7. If login fails or any other check fails, restore the virtual host backup, run nginx -t and reload. Existing production files/database were left intact, so reverting the proxy restores the old site. Do not delete the new database volume or the old one.

This procedure deliberately does not automatically replace a live Nginx config that has not been inspected. The score database starts fresh; anonymous legacy scores cannot be assigned to Google users automatically. No email or phone data is exposed in leaderboard responses. Stage test accounts are never generated on the production stack.
