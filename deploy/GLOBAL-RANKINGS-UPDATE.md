# Global rankings update — all players, all six projects
The existing live PostgreSQL API already shares saved ranks with all viewers. On 30 December 2026, an anonymous read returned one MathNova entry and no entries in the other five projects. The old page selected the empty Blockcraft board by default. The new page opens all six rankings together; each board has Previous/Next controls to browse every scored player, 50 per page, with globally calculated ranks. The same shared rows appear for every account and guests. The personal rank is marked separately.

## Update your existing VPS without losing any accounts or ranks
1. Back up your application files and PostgreSQL data. Use the existing deployment, not a new database. Preserve the live .env and database volume.
2. In the actual existing VPS project directory, copy over the new site/leaderboard.html, site/games/leaderboard-client.js, site/index.html (if you haven't installed the single Play in Browser release), and backend/accounts.py. The API pagination change requires the new backend.
3. Rebuild and restart only the existing API service, keeping the DB and gateway running. For the standard production Nginx stack:

       cd /srv/tahir-vf-accounts
       docker compose -p tahir-accounts-prod -f compose.nginx.yaml up -d --build --no-deps api
       curl -fsS https://tahirportfolio.com/api/health
       curl -fsS "https://tahirportfolio.com/api/leaderboard/mathnova?limit=1&offset=0"

   Use the actual deployment path, Compose file and project name from your VPS if different. The new API result contains offset and next_offset. Never run down -v or replace .env. The site is bind-mounted in the standard gateway configuration. Refresh the browser.
4. Test: sign in to account A, open MathNova through Play in Browser, finish a round, open the in-game leaderboard and wait for “Score saved to the shared leaderboard”. Sign out. Sign in to B in a separate browser profile and visit /leaderboard.html. All six boards should be shown, including A’s MathNova rank. Guests see shared rows but cannot submit scores. For each game with over 50 players, Next reveals later ranks. A stale game open under a changed account must be restarted.

The included stage integration_check.py exercises real PostgreSQL and isolated two-account rankings and pagination. The local unit suite separately tests the rank query on SQL with 123 players per game and no live accounts. Scores remain client-reported. No production accounts or scores were created by this update.
