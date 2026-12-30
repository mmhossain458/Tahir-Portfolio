# Tahir Portfolio — Firebase Authentication Edition

**Current setup:** Follow `deploy/FIREBASE-SETUP.md` first. Google and email/password sign-in now use Firebase Authentication; new Firebase email users verify their email. The VPS still hosts the website and PostgreSQL stores the leaderboards. Guest play, original projects and FormSubmit remain unchanged. Previous local player accounts can still log in through the legacy option. Prior Google users are matched only by verified stable Google subject, not by email. Firebase provider setup and live testing remain required.

The following older OAuth/deployment notes are retained for migration context; use the Firebase setup document for this release.


Complete solar-theme portfolio with the existing ten tabs, six original project links, 20-second introduction and FormSubmit contact form. This release adds a public, same-origin edition of every project and a PostgreSQL-backed leaderboard. It is intended for the Linux VPS at tahirportfolio.com, not a static Netlify deployment.

## Before going live: Google sign-in setup (recommended; independent player login is available)
1. In Google Cloud Console create/select a project, configure Google Auth Platform branding and audience/consent. For testing, add permitted test users; for public Google sign-in, configure the external audience and publish as appropriate.
2. Create an OAuth client of type **Web application**. Set the authorized redirect URI to exactly `https://tahirportfolio.com/auth/callback`. For the isolated stage, also register `http://127.0.0.1:18480/auth/callback` if using that exact browser URL. Use the official Google interface; do not share client secrets in chat or Git.
3. On the VPS put GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET into the deployment's private .env file (chmod 600). Set PUBLIC_ORIGIN to the exact origin, including https in production. Set DATABASE_URL and POSTGRES_PASSWORD using the existing database credentials or create strong new ones for a fresh database. See .env.example.
4. Test the stage before replacing production. The supplied Mac command starts an isolated Docker deployment at /srv/tahir-fullstack-stage, port 18480 loopback. The installer now offers secure interactive OAuth setup. To configure it later, run `python3 deploy/configure-google.py` from that directory, select stage, enter the credentials privately, then run `docker compose -p tahir-stage -f compose.stage.yaml up -d --build` there. Open http://127.0.0.1:18480 through the provided SSH tunnel, not localhost.
5. Test two real Google accounts: confirm that the full portfolio and games open when signed out, Google account selection works, email and picture appear only in your profile, name can be customized, and a score submitted by each account is ranked. Sign out, verify that direct game, video and portfolio URLs remain public, the player profile requires login, and anonymous score submissions are rejected. Check contact delivery in Gmail.
6. Production: back up the current site, database and reverse-proxy configuration. The included Caddyfile gates the private profile page through the authenticated Python API, and routes /api/* and /auth/* to FastAPI. Deploy the complete stack only after reviewing the VPS's existing reverse proxy and port ownership. **Do not simply upload site/ or start another public Caddy on occupied ports.** When using an existing reverse proxy, implement the same auth gate and preserve the origin. A static-only upload cannot enforce login or save scores. Keep HTTPS. The existing live site uses Nginx. See `deploy/PRODUCTION-NGINX.md` for a separate loopback deployment and reversible Nginx cutover plan.

## Leaderboards
| Project | Score |
| --- | --- |
| Blockcraft | Natural blocks mined in survival in a page session |
| Land It or Die | Landing score, 0–100 |
| Castle Tower Fight | Enemies defeated in a completed non-admin run |
| MathNova | Correct answers in a completed round |
| CHOPPER | Rings collected in one flight |
| Neon Rainbow Clock | Countdowns completed in a page session (activity ranking, not a game) |

A single Google account has a personal best per project. Rankings use ties; names may be changed in profile. The score API derives player identity from the server session, not submitted names. Scores are **client-reported, not cheat-proof**; the original games are client-side. The admin controls in Castle Tower Fight are preserved but use of score-affecting admin actions disqualifies new submissions in that page. No old anonymous records are attributed to new Google identities. The original external project URLs remain unchanged and accessible independently of the portfolio; the login gate applies to the portfolio-hosted ranked editions. Original external dependencies (e.g. Three.js) remain.

## Login recovery
Google sign-in still uses the official Google authentication flow. The login page now identifies the failure category (cancelled, expired, missing state/cookie, token exchange, network, identity validation). Server logs contain only fixed failure labels, HTTP status or exception class; never OAuth codes or tokens. Use `docker compose -p tahir-accounts-prod -f compose.nginx.yaml logs --tail=100 api` privately on the VPS to investigate. Check the exact redirect URI and correct client secret in Google Cloud; ensure the consent screen permits the intended user.

If Google fails, visitors can register a separate email/password player account (existing usernames are supported). This is real database-backed authentication, not guest access, using salted scrypt password hashing, rate limits and the existing secure session cookie. Use a unique 8+ character passphrase (15+ strongly recommended for password-only sign-in). Local accounts may register with a private unverified email, and do not claim a verified email or a Google photo. Password reset and linking local accounts to existing Google accounts are not implemented; use a password manager. The previous Google accounts and rankings remain intact. The portfolio, games, video, contact form and read-only rankings are public. Only signed-in players can submit scores; guest scores are not carried into ranked play. Stage tests exercise local registration and login and clean up temporary rows.

## Account privacy
Google account selection uses OAuth authorization code + PKCE, state and nonce. Google verifies identity; only name, verified email and picture are fetched. Profile supports optional phone number, stored privately and not shown in rankings. No Google password, Chrome browsing history, or access to Gmail is requested. Sessions use opaque, hashed database tokens with HttpOnly cookies, Secure on HTTPS, SameSite=Lax and seven-day expiration. Use a nickname if desired. Google credentials are not in this ZIP. The owner needs to establish appropriate privacy notice, data retention/deletion procedure and applicable consent before public release.

## Contact
Existing FormSubmit recipient: muhammadtahirhossain@gmail.com. The contact page uses same-origin relay with an existing direct fallback. FormSubmit activation and its delivery timing are external; check inbox and spam for a real test. FormSubmit acceptance is not proof of inbox delivery.

## Tests
`cd backend && python -m unittest -v` covers mock database gate, scores, private profile, origin validation, OAuth redirect initiation and FormSubmit relay. JavaScript syntax checked across all pages and game scripts. Browser end-to-end and real Google/PostgreSQL deployment not verified in this environment. The stage smoke test checks public game URLs, private profile and authenticated score writes and API health against a running stack. The separate integration check creates two clearly marked temporary local test accounts in the isolated staging database, exercises all six authenticated HTTP score/rank endpoints, verifies persisted scores through real SQL, tests access controls and removes its own rows. It does not simulate or claim a successful Google login. Execute separately with `docker compose -p tahir-stage -f compose.stage.yaml exec -T api python integration_check.py`.

GitHub workflow is opt-in using repository variable DEPLOY_ENABLED and configured SSH secrets. This archive is not a GitHub push or production deployment.
