# Tahir Portfolio — VF (VPS release candidate)

**Not live yet — staged release candidate.** This is a full-stack starter for the next milestone. The original six project URLs remain. All six titles have been verified against the published HTML. Genuine screenshots still need to be captured. A separate Land It or Die leaderboard edition is included, using the published project source; the original link is unchanged.

## How it works
- `site/`: short portfolio and 20-second introduction, plus leaderboard viewer.
- `backend/`: FastAPI + PostgreSQL, using parameterized SQL. The public contact form uses FormSubmit, as requested. The independent Python contact API and optional SMTP worker remain available for learning; they are not used by the website form.
- `GET /api/leaderboard/land-it-or-die`, `POST /api/leaderboard/land-it-or-die` with JSON `{"player":"Player1","score":42}`. Blockcraft is supported too. Client-reported scores are **not verified**. The bundled Land It or Die edition submits the existing 0–100 landing score on successful landings; original external editions are unchanged.
- `POST /api/contact` accepts name, email, subject, message and optional website honeypot.

## Linux deployment
1. Obtain a Linux server with Docker Engine and Docker Compose installed. Clone the GitHub repository into `~/Tahir-Portfolio`. Check that ports 80 and 443 are free and allow them through the firewall. Keep PostgreSQL and API ports private.
2. Copy `.env.example` to `.env`; use a random hex database password in both fields, e.g. with `openssl rand -hex 32`. Provide SMTP credentials securely (never commit them); set permissions with `chmod 600 .env`. Restrict SMTP credentials to a dedicated sender if available.
3. Test first with a staging domain by setting DOMAIN and its DNS A/AAAA records to the server. Only switch the production domain after verifying the deployment. Caddy automatically requests a TLS certificate once DNS and ports are ready.
4. Run `docker compose up -d --build` and `docker compose ps`. Visit `https://YOUR_DOMAIN/api/health`. Submit one FormSubmit test message and check the recipient inbox. Test a score through the API and verify it survives container restart.
5. For the game integration: call the POST endpoint at game over, with the real in-game result and a nickname, then query the leaderboard. Do not collect players' real names or emails. An example is the request schema above; the included leaderboard-enabled edition already calls this API after a successful landing.
6. Enable GitHub Actions only after initial deployment: set repository variable DEPLOY_ENABLED=true and the four secrets DEPLOY_SSH_KEY, DEPLOY_KNOWN_HOSTS, DEPLOY_HOST, DEPLOY_USER. Use a restricted deployment user with access only to this project, verify the host key, and ensure it can pull this repository. Review the workflow. Pushes to main then deploy automatically.

## Operations
Make regular encrypted PostgreSQL backups and restrict access to contact messages. Configure log rotation, monitoring, SMTP delivery health and message retention before public launch. The basic per-IP limiter is single-worker; use a shared rate limiter if scaling. Do not publish until HTTPS, a real database and email are verified. Keep the current V19 website live until the replacement is tested.

## Existing VPS: safe staging first (recommended)
Use the included `Deploy Tahir VPS Stage.command` on the Mac. Extract the entire ZIP, then launch the command from Finder or run `bash "Deploy Tahir VPS Stage.command"` from that extracted directory. It uses the VPS address already supplied, prompts for SSH authentication normally, and deploys to a separate directory and loopback port 18480. It does not modify the production document root, DNS, TLS, or web server configuration. Docker Compose must already be installed. If not, it reports the missing dependency without installing software.

The command verifies the real PostgreSQL-backed API, tests database score writes and reads (and contact writes when mail is disabled), removes the test rows and opens an SSH tunnel for a local preview. Visit http://localhost:18480. The public contact form uses FormSubmit and requires recipient activation. The optional Python contact API stores messages in staging PostgreSQL, but its email worker is disabled until SMTP settings are configured. After checking staging, add SMTP settings to the VPS .env file (do not publish it) and enable the mail profile with `docker compose -p tahir-stage -f compose.stage.yaml --profile mail up -d`. A message saved during staging may be emailed when the worker starts; remove only your own test messages if needed before enabling email.

Next, inspect the existing reverse proxy and make a reviewed change routing /api/ to the tested backend and serving the new site. Do not start the production Caddy container on ports 80/443 alongside an existing web server. Back up the current site and proxy configuration before cutover. Verify actual game integration, database persistence, FormSubmit inbox delivery and HTTPS before switching production. Real project screenshots remain pending. The bundled leaderboard game still needs end-to-end testing on the VPS.

## Solar Flare upgrade
The contact form uses a URL-encoded AJAX POST to avoid a JSON CORS preflight where supported, plus DNS preconnect, immediate sending feedback and a delayed-service notice. FormSubmit remains the external service; its response times and inbox delivery are not guaranteed. All ten portfolio sections and original project links remain.
