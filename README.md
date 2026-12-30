# Tahir Portfolio — VF Player Accounts

Complete solar-theme portfolio with the existing ten tabs, six original project links, 20-second introduction and FormSubmit contact form. This release adds an authenticated, same-origin edition of every project and a PostgreSQL-backed leaderboard. It is intended for the Linux VPS at tahirportfolio.com, not a static Netlify deployment.

## Before going live: Google sign-in setup (required)
1. In Google Cloud Console create/select a project, configure Google Auth Platform branding and audience/consent. For testing, add permitted test users; for public sign-in, configure the external audience and publish as appropriate.
2. Create an OAuth client of type **Web application**. Set the authorized redirect URI to exactly `https://tahirportfolio.com/auth/callback`. For the isolated stage, also register `http://127.0.0.1:18480/auth/callback` if using that exact browser URL. Use the official Google interface; do not share client secrets in chat or Git.
3. On the VPS put GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET into the deployment's private .env file (chmod 600). Set PUBLIC_ORIGIN to the exact origin, including https in production. Set DATABASE_URL and POSTGRES_PASSWORD using the existing database credentials or create strong new ones for a fresh database. See .env.example.
4. Test the stage before replacing production. The supplied Mac command starts an isolated Docker deployment at /srv/tahir-fullstack-stage, port 18480 loopback. After first start, edit that stage's .env securely to include the Google settings and PUBLIC_ORIGIN=http://127.0.0.1:18480, then run `docker compose -p tahir-stage -f compose.stage.yaml up -d --build` there. Open http://127.0.0.1:18480 through the provided SSH tunnel, not localhost.
5. Test two real Google accounts: confirm the login page appears when signed out, Google account selection works, email and picture appear only in your profile, name can be customized, and a score submitted by each account is ranked. Sign out, verify that direct game, video and portfolio URLs redirect to login. Check contact delivery in Gmail.
6. Production: back up the current site, database and reverse-proxy configuration. The included Caddyfile gates all private static files through the authenticated Python API, and routes /api/* and /auth/* to FastAPI. Deploy the complete stack only after reviewing the VPS's existing reverse proxy and port ownership. **Do not simply upload site/ or start another public Caddy on occupied ports.** When using an existing reverse proxy, implement the same auth gate and preserve the origin. A static-only upload cannot enforce login or save scores. Keep HTTPS. Run `docker compose up -d --build` only once the production proxy plan is approved.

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

## Account privacy
Google account selection uses OAuth authorization code + PKCE, state and nonce. Google verifies identity; only name, verified email and picture are fetched. Profile supports optional phone number, stored privately and not shown in rankings. No Google password, Chrome browsing history, or access to Gmail is requested. Sessions use opaque, hashed database tokens with HttpOnly cookies, Secure on HTTPS, SameSite=Lax and seven-day expiration. Use a nickname if desired. Google credentials are not in this ZIP. The owner needs to establish appropriate privacy notice, data retention/deletion procedure and applicable consent before public release.

## Contact
Existing FormSubmit recipient: muhammadtahirhossain@gmail.com. The contact page uses same-origin relay with an existing direct fallback. FormSubmit activation and its delivery timing are external; check inbox and spam for a real test. FormSubmit acceptance is not proof of inbox delivery.

## Tests
`cd backend && python -m unittest -v` covers mock database gate, scores, private profile, origin validation, OAuth redirect initiation and FormSubmit relay. JavaScript syntax checked across all pages and game scripts. Browser end-to-end and real Google/PostgreSQL deployment not verified in this environment. The stage smoke test checks protected direct URLs and API health against a running stack; it does not create fake Google users.

GitHub workflow is opt-in using repository variable DEPLOY_ENABLED and configured SSH secrets. This archive is not a GitHub push or production deployment.
